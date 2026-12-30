// Reference divider (restoring shift/subtract, 1 bit per clock).
// Edge E0 samples start_i=1 while idle. Non-zero divisor: E1..E32 iterate, E33 forms the signed result
// (signs from signed_div_i/opdata*_i at E33), E34 raises ready_o if start_i is still 1.
// Zero divisor: E1 waits, E2 raises ready_o (result 0) if start_i is still 1.
// ready_o/result_o hold while start_i=1 and clear on the first edge that samples start_i=0.
module RefModule (
    input             clk,
    input             rst,
    input             signed_div_i,
    input      [31:0] opdata1_i,
    input      [31:0] opdata2_i,
    input             start_i,
    input             annul_i,
    output     [63:0] result_o,
    output            ready_o
);
    localparam [2:0] S_IDLE = 3'd0, S_BUSY = 3'd1, S_FIX = 3'd2, S_READY = 3'd3, S_Z1 = 3'd4, S_Z2 = 3'd5;

    reg [2:0]  st;
    reg [5:0]  cnt;
    reg [31:0] rem, quo, dvs;
    reg [63:0] res;

    wire [32:0] t    = {rem, quo[31]};
    wire        ge   = (t >= {1'b0, dvs});
    wire [32:0] tsub = t - {1'b0, dvs};

    wire neg_q = signed_div_i & (opdata1_i[31] ^ opdata2_i[31]);
    wire neg_r = signed_div_i & opdata1_i[31];

    assign ready_o  = (st == S_READY);
    assign result_o = (st == S_READY) ? res : 64'd0;

    always @(posedge clk) begin
        if (rst) begin
            st <= S_IDLE; cnt <= 0; rem <= 0; quo <= 0; dvs <= 0; res <= 0;
        end else begin
            case (st)
                S_IDLE: if (start_i) begin
                    cnt <= 0;
                    rem <= 0;
                    quo <= (signed_div_i & opdata1_i[31]) ? (~opdata1_i + 32'd1) : opdata1_i;
                    dvs <= (signed_div_i & opdata2_i[31]) ? (~opdata2_i + 32'd1) : opdata2_i;
                    res <= 0;
                    st  <= (opdata2_i == 32'd0) ? S_Z1 : S_BUSY;
                end
                S_BUSY: begin
                    if (annul_i) st <= S_IDLE;
                    else if (cnt == 6'd32) begin
                        res <= {neg_r ? (~rem + 32'd1) : rem, neg_q ? (~quo + 32'd1) : quo};
                        st  <= S_FIX;
                    end else begin
                        rem <= ge ? tsub[31:0] : t[31:0];
                        quo <= {quo[30:0], ge};
                        cnt <= cnt + 6'd1;
                    end
                end
                S_FIX:   st <= (annul_i || !start_i) ? S_IDLE : S_READY;
                S_READY: if (annul_i || !start_i) st <= S_IDLE;
                S_Z1:    st <= annul_i ? S_IDLE : S_Z2;
                S_Z2:    st <= (annul_i || !start_i) ? S_IDLE : S_READY;
                default: st <= S_IDLE;
            endcase
        end
    end
endmodule
