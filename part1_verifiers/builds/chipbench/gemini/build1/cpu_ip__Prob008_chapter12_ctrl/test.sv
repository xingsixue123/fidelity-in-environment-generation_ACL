`timescale 1 ps/1 ps

module tb();
    logic        rst;
    logic [31:0] excepttype_i;
    logic [31:0] cp0_epc_i;
    logic        stallreq_from_if;
    logic        stallreq_from_id;
    logic        stallreq_from_ex;
    logic        stallreq_from_mem;

    logic [31:0] new_pc_ref, new_pc_dut;
    logic        flush_ref,  flush_dut;
    logic [5:0]  stall_ref,  stall_dut;

    RefModule good1 (
        .rst               (rst),
        .excepttype_i      (excepttype_i),
        .cp0_epc_i         (cp0_epc_i),
        .stallreq_from_if  (stallreq_from_if),
        .stallreq_from_id  (stallreq_from_id),
        .stallreq_from_ex  (stallreq_from_ex),
        .stallreq_from_mem (stallreq_from_mem),
        .new_pc            (new_pc_ref),
        .flush             (flush_ref),
        .stall             (stall_ref)
    );

    TopModule top_module1 (
        .rst               (rst),
        .excepttype_i      (excepttype_i),
        .cp0_epc_i         (cp0_epc_i),
        .stallreq_from_if  (stallreq_from_if),
        .stallreq_from_id  (stallreq_from_id),
        .stallreq_from_ex  (stallreq_from_ex),
        .stallreq_from_mem (stallreq_from_mem),
        .new_pc            (new_pc_dut),
        .flush             (flush_dut),
        .stall             (stall_dut)
    );

    wire [38:0] ref_vec = {new_pc_ref, flush_ref, stall_ref};
    wire [38:0] dut_vec = {new_pc_dut, flush_dut, stall_dut};
    wire tb_match = (ref_vec === (ref_vec ^ dut_vec ^ ref_vec));

    int errors = 0;
    int samples = 0;

    logic [31:0] EXCS [0:6];
    logic [31:0] epcs [0:3];

    task automatic apply_and_check(
        input logic        r,
        input logic [31:0] exc,
        input logic [31:0] epc,
        input logic [3:0]  st
    );
        begin
            rst               = r;
            excepttype_i      = exc;
            cp0_epc_i         = epc;
            {stallreq_from_mem, stallreq_from_ex, stallreq_from_id, stallreq_from_if} = st;
            #5;
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: rst=%b exc=%h st=%b ref=(pc=%h fl=%b st=%b) dut=(pc=%h fl=%b st=%b)",
                             $time, r, exc, st, new_pc_ref, flush_ref, stall_ref, new_pc_dut, flush_dut, stall_dut);
                errors++;
            end
            #5;
        end
    endtask

    initial begin
        int r, e, s;
        EXCS[0] = 32'h0000_0000; EXCS[1] = 32'h0000_0001; EXCS[2] = 32'h0000_0008;
        EXCS[3] = 32'h0000_000a; EXCS[4] = 32'h0000_000c; EXCS[5] = 32'h0000_000d;
        EXCS[6] = 32'h0000_000e;
        epcs[0] = 32'h0000_0000; epcs[1] = 32'h0000_1234;
        epcs[2] = 32'h8000_FFFC; epcs[3] = 32'hDEAD_BEEF;

        // Exhaustive over rst (2) x valid excepttype (7) x all 16 stall combos
        for (r = 0; r < 2; r++) begin
            for (e = 0; e < 7; e++) begin
                for (s = 0; s < 16; s++) begin
                    apply_and_check(r[0], EXCS[e], epcs[(e + s) & 3], s[3:0]);
                end
            end
        end
        // Extra ERET checks with random cp0_epc_i
        for (s = 0; s < 50; s++) begin
            apply_and_check(1'b0, 32'h0000_000e, $urandom, $urandom_range(0, 15));
        end
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
