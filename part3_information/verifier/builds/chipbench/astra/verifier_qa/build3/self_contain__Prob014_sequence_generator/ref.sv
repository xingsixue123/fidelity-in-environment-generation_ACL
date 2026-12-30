module RefModule (
    input wire clk,
    input wire rst_n,
    output logic data
);
reg [5:0] ring;
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin ring<=6'b001011;data<=0;end
 else begin data<=ring[5];ring<={ring[4:0],ring[5]};end
endmodule
