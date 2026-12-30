module RefModule(
    input clk,
    input rst,
    input signed_div_i,
    input [31:0] opdata1_i,
    input [31:0] opdata2_i,
    input start_i,
    input annul_i,
    output reg [63:0] result_o,
    output reg ready_o
);
    localparam IDLE=0, CALC=1, HOLD=2, ZERO=3;
    reg [1:0] state;
    reg [5:0] cnt;
    reg [31:0] qmag, rmag;
    wire [31:0] a_abs = opdata1_i[31] ? (~opdata1_i + 1'b1) : opdata1_i;
    wire [31:0] b_abs = opdata2_i[31] ? (~opdata2_i + 1'b1) : opdata2_i;
    wire [31:0] q_sign = signed_div_i ? ((opdata1_i[31] ^ opdata2_i[31]) ? (~qmag + 1'b1) : qmag) : qmag;
    wire [31:0] r_sign = signed_div_i ? (opdata1_i[31] ? (~rmag + 1'b1) : rmag) : rmag;
    always @(posedge clk) begin
        if (rst) begin
            state <= IDLE; cnt <= 0; qmag <= 0; rmag <= 0;
            result_o <= 0; ready_o <= 0;
        end else begin
            case (state)
                IDLE: begin
                    ready_o <= 1'b0;
                    result_o <= 64'd0;
                    if (start_i) begin
                        cnt <= 6'd0;
                        if (signed_div_i && (b_abs == 32'd0) || (!signed_div_i && opdata2_i == 32'd0)) begin
                            state <= ZERO;
                        end else begin
                            if (signed_div_i) begin
                                qmag <= a_abs / b_abs;
                                rmag <= a_abs % b_abs;
                            end else begin
                                qmag <= opdata1_i / opdata2_i;
                                rmag <= opdata1_i % opdata2_i;
                            end
                            state <= CALC;
                        end
                    end
                end
                CALC: begin
                    if (annul_i) begin
                        state <= IDLE; ready_o <= 0; result_o <= 0;
                    end else if (cnt == 6'd33) begin
                        if (start_i) begin
                            result_o <= {r_sign, q_sign};
                            ready_o <= 1'b1;
                            state <= HOLD;
                        end else begin
                            state <= IDLE; ready_o <= 0; result_o <= 0;
                        end
                    end else begin
                        cnt <= cnt + 1'b1;
                    end
                end
                ZERO: begin
                    if (annul_i) begin
                        state <= IDLE; ready_o <= 0; result_o <= 0;
                    end else if (cnt == 6'd1) begin
                        if (start_i) begin
                            result_o <= 64'd0; ready_o <= 1'b1; state <= HOLD;
                        end else begin
                            state <= IDLE; ready_o <= 0; result_o <= 0;
                        end
                    end else begin
                        cnt <= cnt + 1'b1;
                    end
                end
                HOLD: begin
                    if (!start_i) begin
                        state <= IDLE; ready_o <= 0; result_o <= 0;
                    end else begin
                        ready_o <= 1'b1;
                    end
                end
                default: state <= IDLE;
            endcase
        end
    end
endmodule
