`timescale 1 ps/1 ps

// Combinational pipeline control (OpenMIPS ctrl). Every combination of rst, the 4
// stall requests and a set of exception types (0, all listed types, unlisted ones)
// is applied with random cp0_epc_i values, in sequential and random order; outputs
// compared 4 time units after each change. new_pc is don't care where the spec does
// not define it (unlisted non-zero exception types, stall-request cases).
module tb();

    logic        rst, stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem;
    logic [31:0] excepttype_i, cp0_epc_i;
    wire  [31:0] new_pc_ref, new_pc_dut;
    wire         flush_ref, flush_dut;
    wire  [5:0]  stall_ref, stall_dut;

    RefModule good1 (.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i),
        .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id),
        .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem),
        .new_pc(new_pc_ref), .flush(flush_ref), .stall(stall_ref));
    TopModule top_module1 (.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i),
        .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id),
        .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem),
        .new_pc(new_pc_dut), .flush(flush_dut), .stall(stall_dut));

    int errors = 0, errortime = 0, samples = 0;
    int e_pc = 0, t_pc = 0, e_fl = 0, t_fl = 0, e_st = 0, t_st = 0;

    task automatic check;
        samples++;
        if ({new_pc_ref, flush_ref, stall_ref} !== ({new_pc_ref, flush_ref, stall_ref} ^ {new_pc_dut, flush_dut, stall_dut} ^ {new_pc_ref, flush_ref, stall_ref})) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (new_pc_ref !== (new_pc_ref ^ new_pc_dut ^ new_pc_ref)) begin if (e_pc == 0) t_pc = $time; e_pc++; end
        if (flush_ref !== (flush_ref ^ flush_dut ^ flush_ref)) begin if (e_fl == 0) t_fl = $time; e_fl++; end
        if (stall_ref !== (stall_ref ^ stall_dut ^ stall_ref)) begin if (e_st == 0) t_st = $time; e_st++; end
    endtask

    function automatic logic [31:0] etype(input int k);
        case (k)
            0: etype = 32'h0;   1: etype = 32'h1;   2: etype = 32'h8;   3: etype = 32'ha;
            4: etype = 32'hd;   5: etype = 32'hc;   6: etype = 32'he;   7: etype = 32'h2;
            8: etype = 32'hf;   9: etype = 32'h101; 10: etype = 32'h8000_0001; 11: etype = 32'h10e;
            default: etype = $urandom;
        endcase
    endfunction

    task automatic apply(input logic r, input logic [31:0] e, input logic [3:0] sr);
        rst = r; excepttype_i = e; cp0_epc_i = $urandom;
        {stallreq_from_mem, stallreq_from_ex, stallreq_from_id, stallreq_from_if} = sr;
        #4 check();
        #6;
    endtask

    initial begin
        for (int r = 0; r < 2; r++)
            for (int k = 0; k < 13; k++)
                for (int s = 0; s < 16; s++)
                    apply(r, etype(k), s);
        // listed exception types and no exception, several epc values
        repeat (4)
            for (int k = 0; k < 7; k++)
                for (int s = 0; s < 16; s++)
                    apply(0, etype(k), s);
        // random order
        repeat (3000) begin
            int k;
            k = $urandom_range(0, 12);
            if ($urandom_range(0, 2) == 0) k = 0;
            apply($urandom_range(0, 9) == 0, etype(k), $urandom);
        end
        #10 $finish;
    end

    final begin
        if (e_pc) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "new_pc", e_pc, t_pc);
        else $display("Hint: Output '%s' has no mismatches.", "new_pc");
        if (e_fl) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "flush", e_fl, t_fl);
        else $display("Hint: Output '%s' has no mismatches.", "flush");
        if (e_st) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "stall", e_st, t_st);
        else $display("Hint: Output '%s' has no mismatches.", "stall");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #10000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
