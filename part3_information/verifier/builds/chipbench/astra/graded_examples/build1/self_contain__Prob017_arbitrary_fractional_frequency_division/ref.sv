// Behavioral oracle; see DECISIONS.md for timing and domain assumptions.
module RefModule(
  input wire clk_in,
  input wire rst,
  output logic clk_out
);
integer period_count,cycle_count;reg odd;wire [4:0] divisor=odd?9:8;
always @(posedge clk_in or negedge rst) if(!rst) begin period_count<=0;cycle_count<=0;odd<=0;clk_out<=0;end
else begin
 period_count<=period_count==divisor-1?0:period_count+1;
 cycle_count<=cycle_count==86?0:cycle_count+1;
 if(cycle_count==23 || cycle_count==86) odd<=~odd;
 clk_out<=period_count<=((divisor>>2)+1);
end
endmodule
