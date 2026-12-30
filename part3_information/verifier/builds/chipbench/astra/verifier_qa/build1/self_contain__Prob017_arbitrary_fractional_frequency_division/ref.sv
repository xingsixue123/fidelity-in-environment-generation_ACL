// Reference behavior derived from prompt.txt and the owner clarifications.
module RefModule(
    input wire clk_in,
    input wire rst,
    output logic clk_out);
integer cycle_count,period_count;
reg odd_period;
always @(posedge clk_in or negedge rst)
 if(!rst) begin cycle_count<=0; period_count<=0; odd_period<=0; clk_out<=0; end
 else begin
   cycle_count<=cycle_count==86 ? 0:cycle_count+1;
   if(cycle_count==23 || cycle_count==86) odd_period<=!odd_period;
   period_count<=period_count==(odd_period?8:7) ? 0:period_count+1;
   clk_out<=period_count<=3;
 end
endmodule
