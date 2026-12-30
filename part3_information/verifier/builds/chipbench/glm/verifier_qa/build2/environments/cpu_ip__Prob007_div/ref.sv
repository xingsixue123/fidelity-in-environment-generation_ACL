module RefModule(input clk, input rst, input signed_div_i, input [31:0] opdata1_i,
                 input [31:0] opdata2_i, input start_i, input annul_i,
                 output reg [63:0] result_o, output reg ready_o);
reg busy = 0;
reg holding = 0;
reg [5:0] count = 0;
reg [31:0] a_start, b_start;
reg signed_start;
reg [31:0] quotient, remainder;
reg [31:0] mag_a, mag_b;
always @(posedge clk) begin
    if (rst) begin
        busy <= 0; holding <= 0; count <= 0; ready_o <= 0; result_o <= 64'd0;
    end else if (busy) begin
        if (annul_i) begin
            busy <= 0; count <= 0; ready_o <= 0; result_o <= 64'd0;
        end else begin
            count <= count + 1'b1;
            if ((b_start == 0 && count == 1) || (b_start != 0 && count == 33)) begin
                busy <= 0;
                if (start_i) begin
                    holding <= 1;
                    ready_o <= 1;
                    mag_a = signed_start && a_start[31] ? (~a_start + 1'b1) : a_start;
                    mag_b = signed_start && b_start[31] ? (~b_start + 1'b1) : b_start;
                    quotient = mag_a / mag_b;
                    remainder = mag_a % mag_b;
                    if (signed_start && (a_start[31] ^ b_start[31])) quotient = ~quotient + 1'b1;
                    if (signed_start && a_start[31]) remainder = ~remainder + 1'b1;
                    result_o <= {remainder, quotient};
                end else begin
                    ready_o <= 0; result_o <= 64'd0;
                end
            end
        end
    end else if (holding) begin
        if (!start_i) begin
            holding <= 0; ready_o <= 0; result_o <= 64'd0;
        end
    end else if (start_i) begin
        busy <= 1; count <= 0; ready_o <= 0; result_o <= 64'd0;
        a_start <= opdata1_i; b_start <= opdata2_i; signed_start <= signed_div_i;
    end
end
endmodule
