module RefModule(input clk,input rst_n,input [7:0] a,input [7:0] b,input [7:0] c,output logic [7:0] d);
  logic [7:0] stage1;
  always @(posedge clk or negedge rst_n) begin
    if(!rst_n) begin stage1<=8'b0; d<=8'b0; end
    else begin stage1 <= (a<b ? a : b) < c ? ((a<b ? a : b)) : c; d<=stage1; end
  end
endmodule
