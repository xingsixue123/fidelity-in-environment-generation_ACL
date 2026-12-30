// Behavioral oracle derived from the task prompt.
module RefModule (
    input wire clk,
    input wire rst_n,
    input wire [10-1:0] money,
    input wire set,
    input wire boost,
    output logic [10-1:0] remain,
    output logic yellow,
    output logic red
);
always @(posedge clk or negedge rst_n) begin
 if(!rst_n) begin remain<=0; yellow<=0; red<=0; end
 else begin
  yellow<=remain>0 && remain<10; red<=remain<(boost?2:1);
  if(set) remain<=remain+money;
  else if(remain>=(boost?2:1)) remain<=remain-(boost?2:1);
 end
end
endmodule
