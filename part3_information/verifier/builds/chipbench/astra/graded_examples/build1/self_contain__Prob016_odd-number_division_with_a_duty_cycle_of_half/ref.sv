// Behavioral oracle; see DECISIONS.md for timing and domain assumptions.
module RefModule(
  input wire clk_in,
  input wire rst,
  output logic clk_out7
);
integer count;reg p,n;assign clk_out7=p|n;
always @(posedge clk_in or negedge rst) if(!rst) count<=0;else count<=count==6?0:count+1;
always @(posedge clk_in or negedge rst) if(!rst) p<=0;else if(count==3) p<=1;else if(count==6) p<=0;
always @(negedge clk_in or negedge rst) if(!rst) n<=0;else if(count==3) n<=1;else if(count==6) n<=0;
endmodule
