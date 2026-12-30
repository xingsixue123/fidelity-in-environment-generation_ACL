module RefModule (
    input  logic        clk,
    input  logic        rst,
    input  logic [5:0]  stall,
    input  logic        flush,
    input  logic [31:0] new_pc,
    input  logic        branch_flag_i,
    input  logic [31:0] branch_target_address_i,
    output logic [31:0] pc,
    output logic        ce
);
    always @(posedge clk) begin
        if (rst == 1'b1) begin
            ce <= 1'b0;
        end else begin
            ce <= 1'b1;
        end
    end

    always @(posedge clk) begin
        if (ce == 1'b0) begin
            pc <= 32'h0000_0000;
        end else begin
            if (flush == 1'b1) begin
                pc <= new_pc;
            end else if (stall[0] == 1'b0) begin
                if (branch_flag_i == 1'b1) begin
                    pc <= branch_target_address_i;
                end else begin
                    pc <= pc + 32'd4;
                end
            end
        end
    end
endmodule
