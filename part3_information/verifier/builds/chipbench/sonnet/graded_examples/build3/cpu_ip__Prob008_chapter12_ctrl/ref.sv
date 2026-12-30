// Reference: purely combinational pipeline controller.
// Unspecified values are driven X (don't care in the testbench):
//   * new_pc for a non-zero excepttype_i that is not one of the six listed types
//   * new_pc while only stall requests are active (no reset, no exception)
module RefModule (
    input         rst,
    input  [31:0] excepttype_i,
    input  [31:0] cp0_epc_i,
    input         stallreq_from_if,
    input         stallreq_from_id,
    input         stallreq_from_ex,
    input         stallreq_from_mem,
    output logic [31:0] new_pc,
    output logic        flush,
    output logic [5:0]  stall
);
    always_comb begin
        if (rst === 1'b1) begin
            stall  = 6'b000000;
            flush  = 1'b0;
            new_pc = 32'h0;
        end else if (excepttype_i !== 32'h0) begin
            flush = 1'b1;
            stall = 6'b000000;
            case (excepttype_i)
                32'h00000001: new_pc = 32'h00000020;
                32'h00000008: new_pc = 32'h00000040;
                32'h0000000a: new_pc = 32'h00000040;
                32'h0000000d: new_pc = 32'h00000040;
                32'h0000000c: new_pc = 32'h00000040;
                32'h0000000e: new_pc = cp0_epc_i;
                default:      new_pc = 32'hxxxxxxxx;
            endcase
        end else begin
            flush = 1'b0;
            if (stallreq_from_mem) begin
                stall = 6'b011111; new_pc = 32'hxxxxxxxx;
            end else if (stallreq_from_ex) begin
                stall = 6'b001111; new_pc = 32'hxxxxxxxx;
            end else if (stallreq_from_id) begin
                stall = 6'b000111; new_pc = 32'hxxxxxxxx;
            end else if (stallreq_from_if) begin
                stall = 6'b000111; new_pc = 32'hxxxxxxxx;
            end else begin
                stall = 6'b000000; new_pc = 32'h0;
            end
        end
    end
endmodule
