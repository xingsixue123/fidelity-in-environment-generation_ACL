// Behavioral oracle; only externally specified behavior is modeled.
module RefModule(
    input wire clk,
    input wire rst_n,
    input wire data,
    output logic match,
    output logic not_match);
reg [4:0] history;integer pos;
always @(posedge clk or negedge rst_n) begin
  if(!rst_n) begin history<=0;pos<=0;match<=0;not_match<=0; end
  else begin history<={history[3:0],data};match<=0;not_match<=0;if(pos==5) begin pos<=0;match<=({history,data}==6'b011100);not_match<=({history,data}!=6'b011100);end else pos<=pos+1; end
end
endmodule
