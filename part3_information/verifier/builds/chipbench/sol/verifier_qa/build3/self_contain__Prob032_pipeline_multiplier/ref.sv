module RefModule (input wire clk, input wire rst_n, input wire [3:0] mul_a, input wire [3:0] mul_b, output logic [7:0] mul_out);
logic [7:0] stage; always @(posedge clk) stage<=mul_a*mul_b; always @(posedge clk or negedge rst_n) if(!rst_n) mul_out<=0; else mul_out<=stage;
endmodule
