// Reference: 32-bit restoring divider (shift/subtract), OpenMIPS-style FSM.
//   edge 0  : start_i sampled in FREE -> DIV_ON (or DIV_BY_ZERO), magnitudes latched
//   edge 1..32 : one quotient bit per edge
//   edge 33 : sign fix-up using signed_div_i/opdata1_i/opdata2_i at this edge -> DIV_END
//   edge 34 : DIV_END: ready_o=1/result_o if start_i=1, else discard and go idle
// Divide by zero: edge 0 -> DIV_BY_ZERO, edge 1 -> DIV_END, edge 2 -> ready_o with result 0.
// annul_i sampled 1 in DIV_ON abandons the division (back to FREE, outputs stay 0).
// Synchronous active-high reset.
module RefModule (
    input             clk,
    input             rst,
    input             signed_div_i,
    input      [31:0] opdata1_i,
    input      [31:0] opdata2_i,
    input             start_i,
    input             annul_i,
    output reg [63:0] result_o,
    output reg        ready_o
);
    localparam [1:0] FREE = 2'd0, BYZERO = 2'd1, ON = 2'd2, DEND = 2'd3;

    reg  [1:0]  state;
    reg  [5:0]  cnt;
    reg  [64:0] dividend;
    reg  [31:0] divisor;
    wire [32:0] div_temp = {1'b0, dividend[63:32]} - {1'b0, divisor};
    wire [31:0] mag1 = (signed_div_i && opdata1_i[31]) ? (~opdata1_i + 32'd1) : opdata1_i;
    wire [31:0] mag2 = (signed_div_i && opdata2_i[31]) ? (~opdata2_i + 32'd1) : opdata2_i;

    always @(posedge clk) begin
        if (rst) begin
            state    <= FREE;
            ready_o  <= 1'b0;
            result_o <= 64'd0;
            cnt      <= 6'd0;
            dividend <= 65'd0;
            divisor  <= 32'd0;
        end else begin
            case (state)
                FREE: begin
                    if (start_i && !annul_i) begin
                        if (opdata2_i == 32'd0) begin
                            state <= BYZERO;
                        end else begin
                            state    <= ON;
                            cnt      <= 6'd0;
                            dividend <= {32'd0, mag1, 1'b0};
                            divisor  <= mag2;
                        end
                    end else begin
                        ready_o  <= 1'b0;
                        result_o <= 64'd0;
                    end
                end
                BYZERO: begin
                    dividend <= 65'd0;
                    state    <= DEND;
                end
                ON: begin
                    if (!annul_i) begin
                        if (cnt != 6'd32) begin
                            if (div_temp[32]) dividend <= {dividend[63:0], 1'b0};
                            else              dividend <= {div_temp[31:0], dividend[31:0], 1'b1};
                            cnt <= cnt + 6'd1;
                        end else begin
                            if (signed_div_i && (opdata1_i[31] ^ opdata2_i[31]))
                                dividend[31:0] <= ~dividend[31:0] + 32'd1;
                            if (signed_div_i && opdata1_i[31])
                                dividend[64:33] <= ~dividend[64:33] + 32'd1;
                            state <= DEND;
                            cnt   <= 6'd0;
                        end
                    end else begin
                        state <= FREE;
                    end
                end
                DEND: begin
                    if (start_i) begin
                        result_o <= {dividend[64:33], dividend[31:0]};
                        ready_o  <= 1'b1;
                    end else begin
                        state    <= FREE;
                        ready_o  <= 1'b0;
                        result_o <= 64'd0;
                    end
                end
            endcase
        end
    end
endmodule
