module RefModule(input wire clk,
input wire rst_n,
input wire a,
output logic match);
reg [8:0] q; reg front,back; always @(posedge clk or negedge rst_n) if(!rst_n) begin q<=0; front<=0; back<=0; match<=0; end else begin q<={q[7:0],a}; front<=q[8:6]==3'b011; back<=q[2:0]==3'b110; match<=front && back; end
endmodule
