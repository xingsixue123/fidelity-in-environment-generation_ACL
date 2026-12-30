module RefModule (
    input             clk,
    input             rst,
    input             signed_div_i,
    input  [31:0]     opdata1_i,
    input  [31:0]     opdata2_i,
    input             start_i,
    input             annul_i,
    output [63:0]     result_o,
    output            ready_o
);
    localparam [2:0] IDLE = 3'd0, BUSY = 3'd1, FIX = 3'd2, READY = 3'd3, Z1 = 3'd4, Z2 = 3'd5;

    reg [2:0]  st;
    reg [5:0]  cnt;
    reg [31:0] rem;     // partial remainder
    reg [31:0] quo;     // dividend shifts out, quotient shifts in
    reg [31:0] ds;      // absolute divisor
    reg [63:0] res;     // {remainder, quotient}

    // one restoring-division step: shift {rem,quo[31]} and subtract divisor if possible
    wire [32:0] t    = {rem, quo[31]};
    wire [32:0] dsx  = {1'b0, ds};
    wire        ge   = (t >= dsx);
    wire [32:0] tsub = t - dsx;

    // sign corrections, evaluated at the edge that latches the result
    wire sgn_q = signed_div_i & (opdata1_i[31] ^ opdata2_i[31]);
    wire sgn_r = signed_div_i & opdata1_i[31];

    assign ready_o  = (st == READY);
    assign result_o = (st == READY) ? res : 64'd0;

    always @(posedge clk) begin
        if (rst) begin
            st  <= IDLE;
            cnt <= 6'd0;
            rem <= 32'd0;
            quo <= 32'd0;
            ds  <= 32'd0;
            res <= 64'd0;
        end else begin
            case (st)
                IDLE: begin
                    if (start_i) begin
                        cnt <= 6'd0;
                        rem <= 32'd0;
                        quo <= (signed_div_i & opdata1_i[31]) ? (~opdata1_i + 32'd1) : opdata1_i;
                        ds  <= (signed_div_i & opdata2_i[31]) ? (~opdata2_i + 32'd1) : opdata2_i;
                        if (opdata2_i == 32'd0) begin
                            res <= 64'd0;
                            st  <= Z1;
                        end else begin
                            st  <= BUSY;
                        end
                    end
                end
                BUSY: begin
                    if (annul_i) begin
                        st <= IDLE;
                    end else if (cnt == 6'd32) begin
                        res <= { sgn_r ? (~rem + 32'd1) : rem,
                                 sgn_q ? (~quo + 32'd1) : quo };
                        st  <= FIX;
                    end else begin
                        rem <= ge ? tsub[31:0] : t[31:0];
                        quo <= {quo[30:0], ge};
                        cnt <= cnt + 6'd1;
                    end
                end
                FIX: begin
                    if (annul_i || !start_i) st <= IDLE;
                    else                     st <= READY;
                end
                READY: begin
                    if (annul_i || !start_i) st <= IDLE;
                end
                Z1: begin
                    if (annul_i) st <= IDLE;
                    else         st <= Z2;
                end
                Z2: begin
                    if (annul_i || !start_i) st <= IDLE;
                    else                     st <= READY;
                end
                default: st <= IDLE;
            endcase
        end
    end
endmodule
