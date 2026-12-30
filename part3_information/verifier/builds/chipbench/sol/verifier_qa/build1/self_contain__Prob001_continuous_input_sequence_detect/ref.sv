module RefModule(input wire clk,
input wire rst_n,
input wire a,
output logic match);
reg [7:0] q; always @(posedge clk or negedge rst_n) if(!rst_n) begin q<=0; match<=0; end else begin q<={q[6:0],a}; match<=q==8'b01110001; end
endmodule
