// Reference behavior derived from prompt.txt and the owner clarifications.
module RefModule(
    input wire clk,
    input wire rst_n,
    output logic data);
reg [5:0] pattern;
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin pattern<=6'b001011; data<=0; end
 else begin data<=pattern[5]; pattern<={pattern[4:0],pattern[5]}; end
endmodule
