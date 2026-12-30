// Reference behavior derived from prompt.txt and the owner clarifications.
module RefModule(
    input wire clk,
    input wire rst_n,
    input wire [7:0] a,
    input wire [7:0] b,
    input wire [7:0] c,
    output logic [7:0] d);
reg [7:0] previous_min;
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin previous_min<=0; d<=0; end
 else begin previous_min<=a<b ? (a<c ? a:c):(b<c ? b:c); d<=previous_min; end
endmodule
