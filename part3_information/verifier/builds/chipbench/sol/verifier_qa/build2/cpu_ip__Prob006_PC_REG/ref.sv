module RefModule(clk,rst,stall,flush,new_pc,branch_flag_i,branch_target_address_i,pc,ce);
input clk;input rst;input [5:0] stall;input flush;input [31:0] new_pc;input branch_flag_i;input [31:0] branch_target_address_i;
output [31:0] pc;output ce;
reg [31:0] pc; reg ce; always @(posedge clk) begin ce<=!rst; if(!ce) pc<=0; else if(flush) pc<=new_pc; else if(stall[0]) pc<=pc; else if(branch_flag_i) pc<=branch_target_address_i; else pc<=pc+4; end
endmodule
