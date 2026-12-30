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
    // Purely combinational pipeline controller (the interface has no clock).
    always @* begin
        // defaults: also the "no stall request / no exception" state
        stall  = 6'b000000;
        flush  = 1'b0;
        new_pc = 32'h00000000;
        if (rst) begin
            // everything cleared
            stall  = 6'b000000;
            flush  = 1'b0;
            new_pc = 32'h00000000;
        end else if (excepttype_i != 32'h00000000) begin
            flush = 1'b1;
            stall = 6'b000000;
            case (excepttype_i)
                32'h00000001: new_pc = 32'h00000020;   // interrupt
                32'h00000008: new_pc = 32'h00000040;   // syscall
                32'h0000000a: new_pc = 32'h00000040;   // invalid instruction
                32'h0000000d: new_pc = 32'h00000040;   // trap
                32'h0000000c: new_pc = 32'h00000040;   // overflow
                32'h0000000e: new_pc = cp0_epc_i;      // eret
                default:      new_pc = 32'h00000000;   // not specified by the prompt (masked in tb)
            endcase
        end else begin
            if (stallreq_from_mem)
                stall = 6'b011111;
            else if (stallreq_from_ex)
                stall = 6'b001111;
            else if (stallreq_from_id)
                stall = 6'b000111;
            else if (stallreq_from_if)
                stall = 6'b000111;
        end
    end
endmodule
