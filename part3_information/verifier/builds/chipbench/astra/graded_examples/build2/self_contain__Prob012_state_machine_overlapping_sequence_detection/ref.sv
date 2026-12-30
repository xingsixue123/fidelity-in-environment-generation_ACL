// Behavioral oracle; only externally specified behavior is modeled.
module RefModule(
    input wire clk,
    input wire rst,
    input wire data,
    output logic flag);
reg [3:0] history;
always @(posedge clk or negedge rst) begin
  if(!rst) begin history<=0;flag<=0; end
  else begin history<={history[2:0],data};flag<=(history==4'b1011); end
end
endmodule
