module RefModule(input rst, input [31:0] excepttype_i, input [31:0] cp0_epc_i,
                 input stallreq_from_if, input stallreq_from_id, input stallreq_from_ex,
                 input stallreq_from_mem, output reg [31:0] new_pc, output reg flush,
                 output reg [5:0] stall);
always @* begin
    if (rst) begin
        new_pc = 32'd0; flush = 1'b0; stall = 6'd0;
    end else if (excepttype_i == 32'h1) begin
        new_pc = 32'h20; flush = 1'b1; stall = 6'd0;
    end else if (excepttype_i == 32'h8 || excepttype_i == 32'ha ||
                 excepttype_i == 32'hc || excepttype_i == 32'hd) begin
        new_pc = 32'h40; flush = 1'b1; stall = 6'd0;
    end else if (excepttype_i == 32'he) begin
        new_pc = cp0_epc_i; flush = 1'b1; stall = 6'd0;
    end else if (stallreq_from_mem) begin
        new_pc = 32'd0; flush = 1'b0; stall = 6'b011111;
    end else if (stallreq_from_ex) begin
        new_pc = 32'd0; flush = 1'b0; stall = 6'b001111;
    end else if (stallreq_from_id || stallreq_from_if) begin
        new_pc = 32'd0; flush = 1'b0; stall = 6'b000111;
    end else begin
        new_pc = 32'd0; flush = 1'b0; stall = 6'd0;
    end
end
endmodule
