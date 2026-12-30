module RefModule(clk,rst,stall,flush,new_pc,branch_flag_i,branch_target_address_i,pc,ce);
input wire clk;
input wire rst;
input wire [5:0] stall;
input wire flush;
input wire [31:0] new_pc;
input wire branch_flag_i;
input wire [31:0] branch_target_address_i;
output reg [31:0] pc;
output reg ce;
always @(posedge clk) begin if(rst)ce<=0;else ce<=1;if(!ce)pc<=0;else if(flush)pc<=new_pc;else if(stall[0])pc<=pc;else if(branch_flag_i)pc<=branch_target_address_i;else pc<=pc+4;end
endmodule
