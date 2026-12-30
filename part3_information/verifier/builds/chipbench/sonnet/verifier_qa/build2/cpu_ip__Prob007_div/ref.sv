// Reference: OpenMIPS-style shift-subtract divider.
//   edge 0   : start_i sampled while idle (magnitudes + zero check taken here)
//   edge 1-32: 32 shift/subtract iterations
//   edge 33  : sign fix-up (signed_div_i / opdata1_i / opdata2_i sampled at this edge)
//   edge 34  : result_o / ready_o registered (start_i = 0 here discards the result)
// divide by zero: edge 1 -> wait, edge 2 -> ready_o = 1, result_o = 0.
module RefModule (
    input         clk,
    input         rst,
    input         signed_div_i,
    input  [31:0] opdata1_i,
    input  [31:0] opdata2_i,
    input         start_i,
    input         annul_i,
    output reg [63:0] result_o,
    output reg        ready_o
);
    localparam [1:0] S_FREE = 2'd0, S_ZERO = 2'd1, S_ON = 2'd2, S_END = 2'd3;

    reg  [1:0]  state;
    reg  [5:0]  cnt;
    reg  [64:0] dividend;     // {remainder(32), carry-bit, quotient(32)} working register
    reg  [31:0] divisor;

    wire [32:0] div_temp = {1'b0, dividend[63:32]} - {1'b0, divisor};

    wire [31:0] mag1 = (signed_div_i && opdata1_i[31]) ? (~opdata1_i + 32'd1) : opdata1_i;
    wire [31:0] mag2 = (signed_div_i && opdata2_i[31]) ? (~opdata2_i + 32'd1) : opdata2_i;

    wire        neg_q = signed_div_i && (opdata1_i[31] ^ opdata2_i[31]);
    wire        neg_r = signed_div_i && opdata1_i[31];
    wire [31:0] q_fix = neg_q ? (~dividend[31:0]  + 32'd1) : dividend[31:0];
    wire [31:0] r_fix = neg_r ? (~dividend[64:33] + 32'd1) : dividend[64:33];

    always @(posedge clk) begin
        if (rst) begin
            state    <= S_FREE;
            ready_o  <= 1'b0;
            result_o <= 64'd0;
        end else begin
            case (state)
                S_FREE: begin
                    ready_o  <= 1'b0;
                    result_o <= 64'd0;
                    if (start_i && !annul_i) begin
                        if (opdata2_i == 32'd0) begin
                            state <= S_ZERO;
                        end else begin
                            state    <= S_ON;
                            cnt      <= 6'd0;
                            dividend <= {32'd0, mag1, 1'b0};
                            divisor  <= mag2;
                        end
                    end
                end
                S_ZERO: begin
                    dividend <= 65'd0;
                    state    <= S_END;
                end
                S_ON: begin
                    if (!annul_i) begin
                        if (cnt != 6'd32) begin
                            if (div_temp[32])
                                dividend <= {dividend[63:0], 1'b0};
                            else
                                dividend <= {div_temp[31:0], dividend[31:0], 1'b1};
                            cnt <= cnt + 6'd1;
                        end else begin
                            dividend <= {r_fix, dividend[32], q_fix};
                            state    <= S_END;
                            cnt      <= 6'd0;
                        end
                    end else begin
                        state <= S_FREE;
                    end
                end
                S_END: begin
                    result_o <= {dividend[64:33], dividend[31:0]};
                    ready_o  <= 1'b1;
                    if (!start_i) begin
                        state    <= S_FREE;
                        ready_o  <= 1'b0;
                        result_o <= 64'd0;
                    end
                end
            endcase
        end
    end
endmodule
