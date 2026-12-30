module TopModule (
    input             rst,
    input  [31:0]     excepttype_i,
    input  [31:0]     cp0_epc_i,
    input             stallreq_from_if,
    input             stallreq_from_id,
    input             stallreq_from_ex,
    input             stallreq_from_mem,
    output reg [31:0] new_pc,
    output reg        flush,
    output reg [5:0]  stall
);
    always @(*) begin
        if (rst) begin
            stall  = 6'b000000;
            flush  = 1'b0;
            new_pc = 32'd0;
        end else if (excepttype_i != 32'd0) begin
            flush = 1'b1;
            stall = 6'b000000;
            case (excepttype_i)
                32'h00000001: new_pc = 32'h00000020;   // interrupt
                32'h00000008: new_pc = 32'h00000040;   // syscall
                32'h0000000a: new_pc = 32'h00000040;   // invalid instruction
                32'h0000000d: new_pc = 32'h00000040;   // trap
                32'h0000000c: new_pc = 32'h00000040;   // overflow
                32'h0000000e: new_pc = cp0_epc_i;      // ERET
                default:      new_pc = 32'd0;
            endcase
        end else begin
            flush  = 1'b0;
            new_pc = 32'd0;
            if (stallreq_from_mem)
                stall = 6'b011111;
            else if (stallreq_from_ex)
                stall = 6'b001111;
            else if (stallreq_from_id)
                stall = 6'b000111;
            else if (stallreq_from_if)
                stall = 6'b000111;
            else
                stall = 6'b000000;
        end
    end
endmodule
