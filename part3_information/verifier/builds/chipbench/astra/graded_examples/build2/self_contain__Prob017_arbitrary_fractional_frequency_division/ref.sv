// Behavioral oracle; only externally specified behavior is modeled.
module RefModule(
    input wire clk_in,
    input wire rst,
    output logic clk_out);
integer period_pos,cycle_pos;reg odd;wire [4:0] divisor=odd?9:8;
always @(posedge clk_in or negedge rst) begin
  if(!rst) begin period_pos<=0;cycle_pos<=0;odd<=0;clk_out<=0; end
  else begin period_pos<=(period_pos==divisor-1)?0:period_pos+1;
cycle_pos<=(cycle_pos==86)?0:cycle_pos+1;
if(cycle_pos==23 || cycle_pos==86)odd<=!odd;
clk_out<=(period_pos<=((divisor>>2)+1)); end
end
endmodule
