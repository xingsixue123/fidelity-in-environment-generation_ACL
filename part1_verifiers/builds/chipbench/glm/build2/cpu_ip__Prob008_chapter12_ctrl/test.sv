`timescale 1ns/1ns
module tb;
    reg clk = 0;
    logic rst;
    logic [31:0] excepttype_i;
    logic [31:0] cp0_epc_i;
    logic stallreq_from_if;
    logic stallreq_from_id;
    logic stallreq_from_ex;
    logic stallreq_from_mem;
    wire [31:0] new_pc_ref;
    wire [31:0] new_pc_dut;
    wire flush_ref;
    wire flush_dut;
    wire [5:0] stall_ref;
    wire [5:0] stall_dut;

    integer samples = 0;
    integer errors = 0;
    time first_err = 0;

    task check;
        begin
            samples = samples + 1;
        if (new_pc_ref !== new_pc_dut) begin errors++; if (first_err==0) first_err=$time; end
        if (flush_ref !== flush_dut) begin errors++; if (first_err==0) first_err=$time; end
        if (stall_ref !== stall_dut) begin errors++; if (first_err==0) first_err=$time; end
        end
    endtask

    initial begin #0; forever #5 clk = ~clk; end

    RefModule ref_i (
        .rst(rst),
        .excepttype_i(excepttype_i),
        .cp0_epc_i(cp0_epc_i),
        .stallreq_from_if(stallreq_from_if),
        .stallreq_from_id(stallreq_from_id),
        .stallreq_from_ex(stallreq_from_ex),
        .stallreq_from_mem(stallreq_from_mem),
        .new_pc(new_pc_ref),
        .flush(flush_ref),
        .stall(stall_ref)
    );

    TopModule dut_i (
        .rst(rst),
        .excepttype_i(excepttype_i),
        .cp0_epc_i(cp0_epc_i),
        .stallreq_from_if(stallreq_from_if),
        .stallreq_from_id(stallreq_from_id),
        .stallreq_from_ex(stallreq_from_ex),
        .stallreq_from_mem(stallreq_from_mem),
        .new_pc(new_pc_dut),
        .flush(flush_dut),
        .stall(stall_dut)
    );

    initial begin
rst=1; repeat (3) @(posedge clk); #1 check(); rst=0;
    repeat (1000) begin
        @(negedge clk); #1; rst=0;
        case ($urandom % 6)
            0: excepttype_i = 32'h0;
            1: excepttype_i = 32'h1;
            2: excepttype_i = 32'h8;
            3: excepttype_i = 32'ha;
            4: excepttype_i = 32'hc;
            default: excepttype_i = 32'hd;
        endcase
        cp0_epc_i=$urandom;
        {stallreq_from_if,stallreq_from_id,stallreq_from_ex,stallreq_from_mem}=$urandom;
        #1 check();
    end
    excepttype_i=32'h1; #1 check(); excepttype_i=32'h8; #1 check(); excepttype_i=32'he; #1 check();
        $display("Mismatches: %0d in %0d samples", errors, samples);
        if (errors) $display("First mismatch at %0t", first_err);
        $finish;
    end

    initial begin
        #100000;
        $display("TIMEOUT");
        $display("Mismatches: %0d in %0d samples", errors, samples);
        $finish;
    end
endmodule
