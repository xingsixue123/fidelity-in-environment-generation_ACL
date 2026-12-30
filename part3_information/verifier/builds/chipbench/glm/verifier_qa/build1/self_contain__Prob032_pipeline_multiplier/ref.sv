module RefModule(input clk,input rst_n,input [3:0] mul_a,input [3:0] mul_b,output logic [7:0] mul_out);
  logic [7:0] stage1;
  always @(posedge clk or negedge rst_n) begin
    if(!rst_n) mul_out<=8'b0;
    else begin stage1<=mul_a*mul_b; mul_out<=stage1; end
  end
endmodule
