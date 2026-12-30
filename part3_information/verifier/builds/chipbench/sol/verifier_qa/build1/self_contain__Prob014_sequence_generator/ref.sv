module RefModule(input wire clk,
input wire rst_n,
output logic data);
reg [5:0] q;always @(posedge clk or negedge rst_n) if(!rst_n) begin q<=6'b001011;data<=0;end else begin data<=q[5];q<={q[4:0],q[5]};end
endmodule
