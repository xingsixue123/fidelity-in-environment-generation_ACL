`timescale 1 ps/1 ps
// Reference: pipeline control (stall / flush / exception vector), purely combinational.
// new_pc is not specified while only a stall request is active, nor for a non-zero
// excepttype_i that is not one of the six listed codes -> X (don't care).
module RefModule (
    input  wire        rst,
    input  wire [31:0] excepttype_i,
    input  wire [31:0] cp0_epc_i,
    input  wire        stallreq_from_if,
    input  wire        stallreq_from_id,
    input  wire        stallreq_from_ex,
    input  wire        stallreq_from_mem,
    output logic [31:0] new_pc,
    output logic        flush,
    output logic [5:0]  stall
);
    always @* begin
        if (rst) begin
            stall = 6'b000000; flush = 1'b0; new_pc = 32'd0;
        end else if (excepttype_i != 32'd0) begin
            flush = 1'b1; stall = 6'b000000;
            case (excepttype_i)
                32'h0000_0001: new_pc = 32'h0000_0020;
                32'h0000_0008, 32'h0000_000a, 32'h0000_000d, 32'h0000_000c: new_pc = 32'h0000_0040;
                32'h0000_000e: new_pc = cp0_epc_i;
                default:       new_pc = 32'bx;
            endcase
        end else if (stallreq_from_mem) begin
            stall = 6'b011111; flush = 1'b0; new_pc = 32'bx;
        end else if (stallreq_from_ex) begin
            stall = 6'b001111; flush = 1'b0; new_pc = 32'bx;
        end else if (stallreq_from_id) begin
            stall = 6'b000111; flush = 1'b0; new_pc = 32'bx;
        end else if (stallreq_from_if) begin
            stall = 6'b000111; flush = 1'b0; new_pc = 32'bx;
        end else begin
            stall = 6'b000000; flush = 1'b0; new_pc = 32'd0;
        end
    end
endmodule
