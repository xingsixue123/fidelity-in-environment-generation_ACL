// Reference model: pipeline control (OpenMIPS ctrl), purely combinational.
// new_pc is not specified (-> 'x, don't care) for a non-zero excepttype_i that is not one of
// the six listed codes, and for the stall-request cases (only stall/flush are specified there).
module RefModule (
    input             rst,
    input      [31:0] excepttype_i,
    input      [31:0] cp0_epc_i,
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
            stall = 6'b000000; flush = 1'b0; new_pc = 32'h0;
        end else if (excepttype_i != 32'h0) begin
            flush = 1'b1; stall = 6'b000000;
            case (excepttype_i)
                32'h00000001: new_pc = 32'h00000020;
                32'h00000008,
                32'h0000000a,
                32'h0000000d,
                32'h0000000c: new_pc = 32'h00000040;
                32'h0000000e: new_pc = cp0_epc_i;
                default:      new_pc = 32'hxxxxxxxx;
            endcase
        end else if (stallreq_from_mem) begin
            stall = 6'b011111; flush = 1'b0; new_pc = 32'hxxxxxxxx;
        end else if (stallreq_from_ex) begin
            stall = 6'b001111; flush = 1'b0; new_pc = 32'hxxxxxxxx;
        end else if (stallreq_from_id) begin
            stall = 6'b000111; flush = 1'b0; new_pc = 32'hxxxxxxxx;
        end else if (stallreq_from_if) begin
            stall = 6'b000111; flush = 1'b0; new_pc = 32'hxxxxxxxx;
        end else begin
            stall = 6'b000000; flush = 1'b0; new_pc = 32'h0;
        end
    end
endmodule
