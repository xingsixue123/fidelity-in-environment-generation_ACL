module RefModule(input clk_fast,clk_slow,rst_n,data_in,output data_out);
 reg toggle_fast,sync0,sync1,previous;
 always @(posedge clk_fast or negedge rst_n)begin if(!rst_n)toggle_fast<=0;else if(data_in)toggle_fast<=~toggle_fast;end
 always @(posedge clk_slow or negedge rst_n)begin
  if(!rst_n)begin sync0<=0;sync1<=0;previous<=0;end
  else begin sync0<=toggle_fast;sync1<=sync0;previous<=sync1;end
 end
 assign data_out=sync1^previous;
endmodule
