// Reference: pipeline controller (purely combinational; the interface has no clock).
// Priority: rst > exception (excepttype_i != 0) > stall requests (mem > ex > id/if) > idle.
// new_pc while a stall request is active (no exception) and for unlisted non-zero exception types is
// not specified by the prompt; this reference drives 0 there and the testbench does not compare it.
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
        new_pc = 32'h0000_0000;
        flush  = 1'b0;
        stall  = 6'b000000;
        if (rst) begin
            new_pc = 32'h0000_0000;
            flush  = 1'b0;
            stall  = 6'b000000;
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
        end else if (stallreq_from_mem) begin
            stall = 6'b011111;
        end else if (stallreq_from_ex) begin
            stall = 6'b001111;
        end else if (stallreq_from_id) begin
            stall = 6'b000111;
        end else if (stallreq_from_if) begin
            stall = 6'b000111;
        end
    end
endmodule
