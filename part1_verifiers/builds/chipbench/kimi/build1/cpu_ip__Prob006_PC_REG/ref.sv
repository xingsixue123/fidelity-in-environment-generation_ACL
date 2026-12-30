module RefModule(input logic clk,rst,input logic [5:0] stall,input logic flush,
    input logic [31:0] new_pc,input logic branch_flag_i,input logic [31:0] branch_target_address_i,
    output logic [31:0] pc,output logic ce);
    always_ff @(posedge clk) begin
        if(rst) ce<=0; else ce<=1;
        if(!ce) pc<=0;
        else if(flush) pc<=new_pc;
        else if(stall[0]) pc<=pc;
        else if(branch_flag_i) pc<=branch_target_address_i;
        else pc<=pc+4;
    end
endmodule
