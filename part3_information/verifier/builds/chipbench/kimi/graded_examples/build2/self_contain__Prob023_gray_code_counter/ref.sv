module RefModule(input clk,rst_n,output reg[3:0]gray_out);reg[3:0]bin_out,bin_add_wire;
wire[3:0]gray_wire=(bin_add_wire>>1)^bin_add_wire;
always @(posedge clk or negedge rst_n)if(!rst_n)begin gray_out<=0;bin_out<=0;bin_add_wire<=0;end
else begin
 bin_out[3]<=gray_wire[3];bin_out[2]<=gray_wire[3]^gray_wire[2];
 bin_out[1]<=gray_wire[3]^gray_wire[2]^gray_wire[1];
 bin_out[0]<=gray_wire[3]^gray_wire[2]^gray_wire[1]^gray_wire[0];
 bin_add_wire<=bin_out+1'b1;gray_out<=gray_wire;
end endmodule
