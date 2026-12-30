module TopModule(
    input             clk,
    input             rst,
    input             signed_div_i,
    input      [31:0] opdata1_i,
    input      [31:0] opdata2_i,
    input             start_i,
    input             annul_i,
    output     [63:0] result_o,
    output reg        ready_o
);
    localparam [1:0] IDLE = 2'd0, BUSY = 2'd1, DONE = 2'd2;

    reg [1:0]  state;
    reg [5:0]  cnt;          // clock edges since the start edge
    reg [31:0] dvd, dvs, rem, quo;
    reg [31:0] rq_rem, rq_quo;
    reg        neg_q, neg_r, zero_div;

    wire [5:0]  k       = cnt + 6'd1;          // index of the edge being processed
    wire [32:0] sh      = {rem, dvd[31]};
    wire        ge      = (sh >= {1'b0, dvs});
    wire [31:0] op1_abs = (signed_div_i & opdata1_i[31]) ? (~opdata1_i + 32'd1) : opdata1_i;
    wire [31:0] op2_abs = (signed_div_i & opdata2_i[31]) ? (~opdata2_i + 32'd1) : opdata2_i;

    assign result_o = ready_o ? {rq_rem, rq_quo} : 64'd0;

    always @(posedge clk) begin
        if (rst) begin
            state    <= IDLE;
            cnt      <= 6'd0;
            ready_o  <= 1'b0;
            dvd      <= 32'd0;
            dvs      <= 32'd0;
            rem      <= 32'd0;
            quo      <= 32'd0;
            rq_rem   <= 32'd0;
            rq_quo   <= 32'd0;
            neg_q    <= 1'b0;
            neg_r    <= 1'b0;
            zero_div <= 1'b0;
        end else begin
            case (state)
                IDLE: begin
                    if (start_i && !annul_i) begin
                        state    <= BUSY;
                        cnt      <= 6'd0;
                        dvd      <= op1_abs;
                        dvs      <= op2_abs;
                        rem      <= 32'd0;
                        quo      <= 32'd0;
                        rq_rem   <= 32'd0;
                        rq_quo   <= 32'd0;
                        neg_q    <= signed_div_i & (opdata1_i[31] ^ opdata2_i[31]);
                        neg_r    <= signed_div_i & opdata1_i[31];
                        zero_div <= (opdata2_i == 32'd0);
                    end
                end
                BUSY: begin
                    if (annul_i) begin
                        state <= IDLE;
                    end else begin
                        cnt <= k;
                        // restoring shift-subtract, 32 iterations on edges 1..32
                        if (!zero_div && k <= 6'd32) begin
                            dvd <= {dvd[30:0], 1'b0};
                            if (ge) begin
                                rem <= sh[31:0] - dvs;
                                quo <= {quo[30:0], 1'b1};
                            end else begin
                                rem <= sh[31:0];
                                quo <= {quo[30:0], 1'b0};
                            end
                        end
                        // sign correction on edge 33
                        if (!zero_div && k == 6'd33) begin
                            rq_quo <= neg_q ? (~quo + 32'd1) : quo;
                            rq_rem <= neg_r ? (~rem + 32'd1) : rem;
                        end
                        // ready on edge 34 (edge 2 when divisor is zero)
                        if (k == (zero_div ? 6'd2 : 6'd34)) begin
                            if (start_i) begin
                                state   <= DONE;
                                ready_o <= 1'b1;
                            end else begin
                                state <= IDLE;   // start dropped: result discarded
                            end
                        end
                    end
                end
                DONE: begin
                    if (!start_i || annul_i) begin
                        state   <= IDLE;
                        ready_o <= 1'b0;
                    end
                end
                default: state <= IDLE;
            endcase
        end
    end
endmodule
