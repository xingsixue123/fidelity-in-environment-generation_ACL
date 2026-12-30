// Reference behavior derived from prompt.txt and the owner clarifications.
module RefModule(
    input wire clk,
    input wire rst_n,
    input wire a,
    output logic match);
reg [8:0] history;
reg front,back;
always @(posedge clk or negedge rst_n)
  if(!rst_n) begin history<=0; front<=0; back<=0; end
  else begin history<={history[7:0],a}; front<=history[8:6]==3'b011; back<=history[2:0]==3'b110; end
assign match=front & back;
endmodule
