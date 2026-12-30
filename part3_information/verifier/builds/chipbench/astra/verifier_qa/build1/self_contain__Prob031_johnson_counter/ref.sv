// Reference behavior derived from prompt.txt and the owner clarifications.
module RefModule(
    input wire clk,
    input wire rst_n,
    output logic [3:0] Q);
always @(posedge clk or negedge rst_n)
 if(!rst_n) Q<=0; else Q<={~Q[0],Q[3:1]};
endmodule
