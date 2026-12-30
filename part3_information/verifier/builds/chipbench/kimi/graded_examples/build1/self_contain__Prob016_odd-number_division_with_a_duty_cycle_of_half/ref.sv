module RefModule #(parameter N=7)(input rst,clk_in,output clk_out7);
 reg [3:0] count;reg clkp,clkn;
 always @(posedge clk_in or negedge rst)begin
  if(!rst)begin count<=0;clkp<=0;end
  else begin count<=(count==N-1)?0:count+1;if(count==(N>>1))clkp<=1;else if(count==N-1)clkp<=0;end
 end
 always @(negedge clk_in or negedge rst)begin
  if(!rst)clkn<=0;else if(count==(N>>1))clkn<=1;else if(count==N-1)clkn<=0;
 end
 assign clk_out7=clkp|clkn;
endmodule
