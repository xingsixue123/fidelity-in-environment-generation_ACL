// Reference behavior derived from prompt.txt and the owner clarifications.
module RefModule(
    input wire clk,
    input wire rst_n,
    input wire [3:0] mul_a,
    input wire [3:0] mul_b,
    output logic [7:0] mul_out);
reg [7:0] product;
always @(posedge clk) product<=mul_a*mul_b;
always @(posedge clk or negedge rst_n)
 if(!rst_n) mul_out<=0; else mul_out<=product;
endmodule
