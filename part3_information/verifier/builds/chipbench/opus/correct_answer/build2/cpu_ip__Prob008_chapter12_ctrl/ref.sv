module RefModule (
    input  wire        rst,
    input  wire [31:0] excepttype_i,
    input  wire [31:0] cp0_epc_i,
    input  wire        stallreq_from_if,
    input  wire        stallreq_from_id,
    input  wire        stallreq_from_ex,
    input  wire        stallreq_from_mem,
    output reg  [31:0] new_pc,
    output reg         flush,
    output reg  [5:0]  stall
);
    always @(*) begin
        new_pc = 32'd0;
        flush  = 1'b0;
        stall  = 6'b000000;
        if (!rst) begin
            if (excepttype_i != 32'd0) begin
                flush = 1'b1;
                case (excepttype_i)
                    32'h0000_0001: new_pc = 32'h0000_0020;   // interrupt
                    32'h0000_0008,                            // syscall
                    32'h0000_000a,                            // invalid instruction
                    32'h0000_000d,                            // trap
                    32'h0000_000c: new_pc = 32'h0000_0040;   // overflow
                    32'h0000_000e: new_pc = cp0_epc_i;       // eret
                    default:       new_pc = 32'd0;           // unlisted type: unspecified (masked by tb)
                endcase
            end
            else if (stallreq_from_mem) stall = 6'b011111;
            else if (stallreq_from_ex)  stall = 6'b001111;
            else if (stallreq_from_id)  stall = 6'b000111;
            else if (stallreq_from_if)  stall = 6'b000111;
        end
    end
endmodule
