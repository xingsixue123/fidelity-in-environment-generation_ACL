`timescale 1 ps/1 ps

// Combinational pipeline control: all 16 stall-request combinations with and without each listed
// exception code, random other exception codes, random EPC values, and rst. new_pc is not compared where the
// specification leaves it open (unlisted non-zero exception code, stall request being served).
module tb();
    logic rst;
    logic [31:0] excepttype_i;
    logic [31:0] cp0_epc_i;
    logic stallreq_from_if;
    logic stallreq_from_id;
    logic stallreq_from_ex;
    logic stallreq_from_mem;
    wire [31:0] new_pc_ref, new_pc_dut;
    wire flush_ref, flush_dut;
    wire [5:0] stall_ref, stall_dut;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    RefModule good1 (.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i), .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id), .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem), .new_pc(new_pc_ref), .flush(flush_ref), .stall(stall_ref));
    TopModule top_module1 (.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i), .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id), .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem), .new_pc(new_pc_dut), .flush(flush_dut), .stall(stall_dut));

    int errors = 0, samples = 0;
    int errc[3]; int errt[3];
    bit chk_en = 0;
    bit en_new_pc = 1;
    bit en_flush = 1;
    bit en_stall = 1;

    task automatic note(input int i, inout bit bad);
        if (errc[i] == 0) errt[i] = $time;
        errc[i]++; bad = 1;
    endtask

    task automatic check();
        bit bad;
        bad = 0;
        if (chk_en) begin
            samples++;
            if (en_new_pc && new_pc_ref !== 'x && new_pc_ref !== new_pc_dut) note(0, bad);
            if (en_flush && flush_ref !== 'x && flush_ref !== flush_dut) note(1, bad);
            if (en_stall && stall_ref !== 'x && stall_ref !== stall_dut) note(2, bad);
            if (bad) errors++;
        end
    endtask

    // sample 1 ps before every clock edge
    initial begin #4; forever begin check(); #5; end end

    logic [31:0] codes [0:7];
    initial begin
        codes[0] = 32'h0; codes[1] = 32'h1; codes[2] = 32'h8; codes[3] = 32'ha;
        codes[4] = 32'hd; codes[5] = 32'hc; codes[6] = 32'he; codes[7] = 32'h0;
    end

    initial begin : stimulus
        rst = 1; excepttype_i = 0; cp0_epc_i = 0; {stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem} = 0;
        @(negedge clk); chk_en = 1;
        for (int r = 1; r >= 0; r--)
            for (int c = 0; c < 8; c++)
                for (int s = 0; s < 16; s++) begin
                    rst = r; excepttype_i = codes[c]; cp0_epc_i = $urandom;
                    {stallreq_from_mem, stallreq_from_ex, stallreq_from_id, stallreq_from_if} = s[3:0];
                    @(negedge clk);
                end
        repeat (3000) begin
            rst = ($urandom_range(0, 15) == 0);
            case ($urandom_range(0, 5))
                0, 1: excepttype_i = 0;
                2, 3: excepttype_i = codes[$urandom_range(1, 6)];
                4: excepttype_i = $urandom_range(1, 20);
                default: excepttype_i = $urandom;
            endcase
            cp0_epc_i = $urandom;
            {stallreq_from_mem, stallreq_from_ex, stallreq_from_id, stallreq_from_if} = $urandom;
            @(negedge clk);
        end
        report();
        $finish;
    end

    task automatic report();
        if (errc[0]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "new_pc", errc[0], errt[0]);
        else $display("Hint: Output '%s' has no mismatches.", "new_pc");
        if (errc[1]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "flush", errc[1], errt[1]);
        else $display("Hint: Output '%s' has no mismatches.", "flush");
        if (errc[2]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "stall", errc[2], errt[2]);
        else $display("Hint: Output '%s' has no mismatches.", "stall");
        $display("Hint: Total mismatched samples is %0d out of %0d samples", errors, samples);
    endtask

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #10000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
