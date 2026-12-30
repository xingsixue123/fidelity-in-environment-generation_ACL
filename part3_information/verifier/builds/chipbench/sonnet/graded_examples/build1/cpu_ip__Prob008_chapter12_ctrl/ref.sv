`timescale 1ns/1ps
`default_nettype wire
// Pipeline controller: purely combinational.
//   rst                      -> everything 0
//   excepttype_i != 0        -> flush=1, stall=0, new_pc = vector (0x20 interrupt, 0x40 syscall/invalid/trap/overflow, cp0_epc_i for ERET)
//   else stall requests      -> mem 011111 > ex 001111 > id/if 000111, flush=0, new_pc=0
//   else                     -> all 0
// (new_pc for a non-zero excepttype_i that is not in the list is not defined by the prompt; 0 is used here.)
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
    always @* begin
        new_pc = 32'h0000_0000;
        flush  = 1'b0;
        stall  = 6'b000000;
        if (rst) begin
            // all outputs stay at 0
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
