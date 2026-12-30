module RefModule(input clk,input rst_n,input [7:0] a,b,c,output reg [7:0] d);
  reg [7:0] minimum;
  always @(posedge clk or negedge rst_n)
    if (!rst_n) begin minimum<=0; d<=0; end
    else begin
      minimum <= (a<=b && a<=c) ? a : ((b<=c) ? b : c);
      d <= minimum;
    end
endmodule
