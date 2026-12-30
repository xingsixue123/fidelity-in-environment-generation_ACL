module RefModule (
    input wire clk_in,
    input wire rst,
    output logic clk_out
);
integer cyc_cnt,period_count;
reg odd_period;
wire [4:0] divisor=odd_period?9:8;
always @(posedge clk_in or negedge rst)
 if(!rst) begin cyc_cnt<=0;period_count<=0;odd_period<=0;clk_out<=0;end
 else begin
  cyc_cnt<=cyc_cnt==86?0:cyc_cnt+1;
  if(cyc_cnt==23 || cyc_cnt==86) odd_period<=!odd_period;
  period_count<=period_count==divisor-1?0:period_count+1;
  clk_out<=period_count<=((divisor>>2)+1);
 end
endmodule
