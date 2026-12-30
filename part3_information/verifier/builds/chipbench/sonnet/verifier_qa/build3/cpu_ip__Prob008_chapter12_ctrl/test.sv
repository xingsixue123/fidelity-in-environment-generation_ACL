`timescale 1ns/1ps

// Combinational block: a free-running clock only times stimulus (1 ns after each rising edge) and
// sampling (+0.5, +2, +5.5, +9.5 ns after each rising edge).
// Only the listed exception types (1, 8, a, c, d, e) are applied.  new_pc is not compared while a stall
// request is being served without reset/exception (don't care there).
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg         rst;
    reg  [31:0] excepttype_i, cp0_epc_i;
    reg         stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem;
    wire [31:0] new_pc_ref, new_pc_dut;
    wire        flush_ref, flush_dut;
    wire [5:0]  stall_ref, stall_dut;

    RefModule ref_i (.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i),
                     .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id),
                     .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem),
                     .new_pc(new_pc_ref), .flush(flush_ref), .stall(stall_ref));
    TopModule dut_i (.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i),
                     .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id),
                     .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem),
                     .new_pc(new_pc_dut), .flush(flush_dut), .stall(stall_dut));

    integer errors = 0, samples = 0, e_pc = 0, e_fl = 0, e_st = 0;

    function automatic bit bad_bits(input logic [255:0] r, input logic [255:0] d, input int w);
        bad_bits = 1'b0;
        for (int i = 0; i < w; i++)
            if (r[i] !== 1'bx && r[i] !== d[i]) bad_bits = 1'b1;
    endfunction

    task automatic check;
        bit e, pc_dc;
        e = 1'b0;
        pc_dc = (rst === 1'b0) && (excepttype_i === 32'h0) &&
                (stallreq_from_if | stallreq_from_id | stallreq_from_ex | stallreq_from_mem);
        if (!pc_dc && bad_bits(new_pc_ref, new_pc_dut, 32)) begin e = 1; e_pc++; end
        if (bad_bits(flush_ref, flush_dut, 1))              begin e = 1; e_fl++; end
        if (bad_bits(stall_ref, stall_dut, 6))              begin e = 1; e_st++; end
        samples++;
        if (e) errors++;
    endtask

    always @(posedge clk) begin
        #0.5 check();
        #1.5 check();
        #3.5 check();
        #4.0 check();
    end

    // ---------------- stimulus ----------------
    reg [31:0] exc_list [0:6];
    task automatic apply(input r, input [31:0] exc, input [31:0] epc, input [3:0] sr);
        begin
            @(posedge clk); #1;
            rst = r; excepttype_i = exc; cp0_epc_i = epc;
            {stallreq_from_mem, stallreq_from_ex, stallreq_from_id, stallreq_from_if} = sr;
        end
    endtask

    integer seed, i, j, k, m;
    reg [31:0] r1;
    initial begin
        seed = 32'h12c7a;
        exc_list[0] = 32'h0; exc_list[1] = 32'h1; exc_list[2] = 32'h8; exc_list[3] = 32'ha;
        exc_list[4] = 32'hd; exc_list[5] = 32'hc; exc_list[6] = 32'he;
        rst = 0; excepttype_i = 0; cp0_epc_i = 0;
        {stallreq_from_mem, stallreq_from_ex, stallreq_from_id, stallreq_from_if} = 4'b0;
        // exhaustive over rst x exception type x stall requests x several EPC values
        for (m = 0; m < 4; m = m + 1)
            for (i = 0; i < 2; i = i + 1)
                for (j = 0; j < 7; j = j + 1)
                    for (k = 0; k < 16; k = k + 1) begin
                        case (m)
                            0: r1 = $random(seed);
                            1: r1 = 32'h0;
                            2: r1 = 32'hFFFF_FFFF;
                            default: r1 = 32'h8000_0100 + k;
                        endcase
                        apply(i[0], exc_list[j], r1, k[3:0]);
                    end
        // random sequences (also exercises changes between stall branches and idle)
        repeat (4000) begin
            r1 = $random(seed);
            apply(($random(seed) & 7) == 0, exc_list[$unsigned($random(seed)) % 7], $random(seed),
                  (($random(seed) & 3) == 0) ? 4'b0 : $random(seed));
        end
        // idle state after every kind of event (new_pc must be 0 and stall 0 again)
        for (j = 1; j < 7; j = j + 1) begin
            apply(0, exc_list[j], 32'hCAFE_0000 + j, 4'b0000);
            apply(0, 32'h0, 32'hCAFE_0000 + j, 4'b0000);
            apply(0, 32'h0, 32'hCAFE_0000 + j, 4'b1010);
            apply(0, 32'h0, 32'hCAFE_0000 + j, 4'b0000);
        end
        apply(0, 32'h0, 32'h0, 4'b0);
        apply(0, 32'h0, 32'h0, 4'b0);
        $finish;
    end

    final begin
        if (e_pc) $display("Hint: Output 'new_pc' has %0d mismatching samples.", e_pc); else $display("Hint: Output 'new_pc' has no mismatches.");
        if (e_fl) $display("Hint: Output 'flush' has %0d mismatching samples.", e_fl);  else $display("Hint: Output 'flush' has no mismatches.");
        if (e_st) $display("Hint: Output 'stall' has %0d mismatching samples.", e_st);  else $display("Hint: Output 'stall' has no mismatches.");
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #10000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
