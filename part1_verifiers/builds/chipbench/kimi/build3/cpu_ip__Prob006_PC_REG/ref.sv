module RefModule(input clk,rst,input [5:0] stall,input flush,input [31:0] new_pc,
    input branch_flag_i,input [31:0] branch_target_address_i,
    output logic [31:0] pc,output logic ce);
    always @(posedge clk) begin
        if (rst) ce<=0;
        else ce<=1;
        if (!ce) pc<=0;
        else if (flush) pc<=new_pc;
        else if (!stall[0]) begin
            if (branch_flag_i) pc<=branch_target_address_i;
            else pc<=pc+4;
        end
    end
endmodule
