// Reference model for the pipeline controller (purely combinational, written from the task prompt).
//   rst                      : stall=0, flush=0, new_pc=0
//   excepttype_i != 0        : flush=1, stall=0, new_pc = vector (1->0x20, 8/a/d/c->0x40, e->cp0_epc_i)
//   else stall requests      : mem -> 011111, ex -> 001111, id/if -> 000111 (flush=0)
//   else                     : stall=0, flush=0, new_pc=0
// (new_pc for unlisted exception values and while stalling is not specified by the prompt;
//  this model drives 0 there and the testbench does not compare it.)
module RefModule (
    input         rst,
    input  [31:0] excepttype_i,
    input  [31:0] cp0_epc_i,
    input         stallreq_from_if,
    input         stallreq_from_id,
    input         stallreq_from_ex,
    input         stallreq_from_mem,
    output [31:0] new_pc,
    output        flush,
    output [5:0]  stall
);
    reg [31:0] new_pc_r;
    reg        flush_r;
    reg [5:0]  stall_r;

    always @(rst or excepttype_i or cp0_epc_i or stallreq_from_if or stallreq_from_id or
             stallreq_from_ex or stallreq_from_mem) begin
        new_pc_r = 32'd0;
        flush_r  = 1'b0;
        stall_r  = 6'b000000;
        if (rst) begin
            // all outputs cleared
        end else if (excepttype_i != 32'd0) begin
            flush_r = 1'b1;
            case (excepttype_i)
                32'h00000001: new_pc_r = 32'h00000020;
                32'h00000008: new_pc_r = 32'h00000040;
                32'h0000000a: new_pc_r = 32'h00000040;
                32'h0000000d: new_pc_r = 32'h00000040;
                32'h0000000c: new_pc_r = 32'h00000040;
                32'h0000000e: new_pc_r = cp0_epc_i;
                default:      new_pc_r = 32'd0;
            endcase
        end else if (stallreq_from_mem) begin
            stall_r = 6'b011111;
        end else if (stallreq_from_ex) begin
            stall_r = 6'b001111;
        end else if (stallreq_from_id) begin
            stall_r = 6'b000111;
        end else if (stallreq_from_if) begin
            stall_r = 6'b000111;
        end
    end

    assign new_pc = new_pc_r;
    assign flush  = flush_r;
    assign stall  = stall_r;
endmodule
