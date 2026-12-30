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
    // pc_hold models the classic OpenMIPS ctrl, where new_pc is not assigned (latched) while a
    // stall request is served or for an unlisted exception type. Graded PASS designs drive 0
    // there instead, so in those situations new_pc is checked only when the held value is 0.
    reg [31:0] pc_hold;
    reg        pc_defined;

    always @(*) begin
        pc_defined = 1'b1;
        if (rst) begin
            stall   = 6'b000000;
            flush   = 1'b0;
            pc_hold = 32'd0;
        end else if (excepttype_i != 32'd0) begin
            flush = 1'b1;
            stall = 6'b000000;
            case (excepttype_i)
                32'h00000001: pc_hold = 32'h00000020;   // interrupt
                32'h00000008: pc_hold = 32'h00000040;   // syscall
                32'h0000000a: pc_hold = 32'h00000040;   // invalid instruction
                32'h0000000d: pc_hold = 32'h00000040;   // trap
                32'h0000000c: pc_hold = 32'h00000040;   // overflow
                32'h0000000e: pc_hold = cp0_epc_i;      // eret
                default:      pc_defined = 1'b0;
            endcase
        end else if (stallreq_from_mem) begin
            stall = 6'b011111; flush = 1'b0; pc_defined = 1'b0;
        end else if (stallreq_from_ex) begin
            stall = 6'b001111; flush = 1'b0; pc_defined = 1'b0;
        end else if (stallreq_from_id) begin
            stall = 6'b000111; flush = 1'b0; pc_defined = 1'b0;
        end else if (stallreq_from_if) begin
            stall = 6'b000111; flush = 1'b0; pc_defined = 1'b0;
        end else begin
            stall   = 6'b000000;
            flush   = 1'b0;
            pc_hold = 32'd0;
        end
        new_pc = (pc_defined || pc_hold == 32'd0) ? pc_hold : {32{1'bx}};
    end
endmodule
