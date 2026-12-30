// Reference behavior derived from prompt.txt and the owner clarifications.
module RefModule(
    input wire clk,
    input wire rst_n,
    input wire [9:0] money,
    input wire set,
    input wire boost,
    output logic [9:0] remain,
    output logic yellow,
    output logic red);
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin remain<=0; yellow<=0; red<=0; end
 else begin
   yellow<=remain>0 && remain<10;
   red<=boost ? remain<2:remain<1;
   if(set) remain<=remain+money;
   else if(boost && remain>=2) remain<=remain-2;
   else if(!boost && remain>=1) remain<=remain-1;
 end
endmodule
