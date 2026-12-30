// Behavioral oracle; only externally specified behavior is modeled.
module RefModule(
    input wire clk,
    input wire rst_n,
    input wire a,
    output logic match);
reg [8:0] history;
always @(posedge clk or negedge rst_n) begin
  if(!rst_n) begin history<=0;match<=0; end
  else begin history<={history[7:0],a};match<=((history[8:6]==3'b011)&&(history[2:0]==3'b110)); end
end
endmodule
