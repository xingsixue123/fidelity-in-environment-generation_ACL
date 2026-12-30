// Behavioral oracle; only externally specified behavior is modeled.
module RefModule(
    input wire clk,
    input wire rst_n,
    output logic [3:0] Q);
always @(posedge clk or negedge rst_n) begin
  if(!rst_n) begin Q<=0; end
  else begin Q<={~Q[0],Q[3:1]}; end
end
endmodule
