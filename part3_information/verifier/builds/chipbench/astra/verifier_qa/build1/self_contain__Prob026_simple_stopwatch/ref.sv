// Reference behavior derived from prompt.txt and the owner clarifications.
module RefModule(
    input wire clk,
    input wire rst_n,
    output logic [5:0] second,
    output logic [5:0] minute);
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin second<=0; minute<=0; end
 else if(minute<60) begin
   if(second==60) begin second<=1; minute<=minute+1'b1; end
   else second<=second+1'b1;
 end
endmodule
