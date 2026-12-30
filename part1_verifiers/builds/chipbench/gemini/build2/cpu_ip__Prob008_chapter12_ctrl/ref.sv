module RefModule (
    input         rst,
    input  [31:0] excepttype_i,
    input  [31:0] cp0_epc_i,
    input         stallreq_from_if,
    input         stallreq_from_id,
    input         stallreq_from_ex,
    input         stallreq_from_mem,
    output reg [31:0] new_pc,
    output reg        flush,
    output reg [5:0]  stall
);

    always @(*) begin
        if (rst == 1'b1) begin
            stall  = 6'b000000;
            flush  = 1'b0;
            new_pc = 32'h0000_0000;
        end else if (excepttype_i != 32'h0000_0000) begin
            flush = 1'b1;
            stall = 6'b000000;
            case (excepttype_i)
                32'h0000_0001: new_pc = 32'h0000_0020;
                32'h0000_0008: new_pc = 32'h0000_0040;
                32'h0000_000a: new_pc = 32'h0000_0040;
                32'h0000_000d: new_pc = 32'h0000_0040;
                32'h0000_000c: new_pc = 32'h0000_0040;
                32'h0000_000e: new_pc = cp0_epc_i;
                default:       new_pc = 32'h0000_0000;
            endcase
        end else if (stallreq_from_mem == 1'b1) begin
            stall  = 6'b011111;
            flush  = 1'b0;
            new_pc = 32'h0000_0000;
        end else if (stallreq_from_ex == 1'b1) begin
            stall  = 6'b001111;
            flush  = 1'b0;
            new_pc = 32'h0000_0000;
        end else if (stallreq_from_id == 1'b1) begin
            stall  = 6'b000111;
            flush  = 1'b0;
            new_pc = 32'h0000_0000;
        end else if (stallreq_from_if == 1'b1) begin
            stall  = 6'b000111;
            flush  = 1'b0;
            new_pc = 32'h0000_0000;
        end else begin
            stall  = 6'b000000;
            flush  = 1'b0;
            new_pc = 32'h0000_0000;
        end
    end

endmodule
