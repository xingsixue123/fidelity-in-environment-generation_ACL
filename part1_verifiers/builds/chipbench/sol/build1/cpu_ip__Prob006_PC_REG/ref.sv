module RefModule (input clk, input rst, input flush, input branch_flag_i, input [5:0] stall, input [31:0] new_pc, input [31:0] branch_target_address_i, output reg [31:0] pc, output reg ce);



initial begin pc=0; ce=0; end
always @(posedge clk) begin
 ce<=!rst;
 if (!ce) pc<=0;
 else if(flush) pc<=new_pc;
 else if(stall[0]) pc<=pc;
 else if(branch_flag_i) pc<=branch_target_address_i;
 else pc<=pc+4;
end
endmodule
