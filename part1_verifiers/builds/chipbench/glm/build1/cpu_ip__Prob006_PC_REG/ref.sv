module RefModule(
    input  logic clk,
    input  logic rst,
    input  logic [5:0] stall,
    input  logic flush,
    input  logic [31:0] new_pc,
    input  logic branch_flag_i,
    input  logic [31:0] branch_target_address_i,
    output logic [31:0] pc,
    output logic ce
);
    always_ff @(posedge clk) begin
        ce <= !rst;
        if (!ce || rst)
            pc <= 32'b0;
        else if (flush)
            pc <= new_pc;
        else if (!stall[0] && branch_flag_i)
            pc <= branch_target_address_i;
        else if (!stall[0])
            pc <= pc + 32'd4;
    end
endmodule
