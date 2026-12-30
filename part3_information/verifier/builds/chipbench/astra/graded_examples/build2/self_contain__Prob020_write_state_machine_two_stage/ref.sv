// Behavioral oracle; only externally specified behavior is modeled.
module RefModule(
    input wire clk,
    input wire rst,
    input wire data,
    output logic flag);
integer state;assign flag=rst && state==4;
always @(posedge clk or negedge rst) begin
  if(!rst) begin state<=0; end
  else begin if(state==4) state<=data?1:0; else if(data) state<=state+1; end
end
endmodule
