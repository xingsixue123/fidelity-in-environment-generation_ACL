// Behavioral oracle; see DECISIONS.md for timing and domain assumptions.
module RefModule(
  input wire clk,
  input wire rst_n,
  input wire data,
  output logic match,
  output logic not_match
);
integer count; reg [5:0] bits; reg done, good;
assign match=rst_n && done && good; assign not_match=rst_n && done && !good;
always @(posedge clk or negedge rst_n) if(!rst_n) begin count<=0; bits<=0;done<=0;good<=0; end
else begin bits<={bits[4:0],data};done<=(count==5);good<=({bits[4:0],data}==6'b011100);count<=(count==5)?0:count+1;end
endmodule
