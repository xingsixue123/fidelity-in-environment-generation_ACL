`timescale 1ns/1ps

module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg rst;
    reg [31:0] excepttype_i, cp0_epc_i;
    reg stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem;
    wire [31:0] new_pc_ref, new_pc_dut;
    wire flush_ref, flush_dut;
    wire [5:0] stall_ref, stall_dut;
    integer errors = 0, samples = 0, i;
    reg [31:0] excs [0:6];

    RefModule r(.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i),
        .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id),
        .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem),
        .new_pc(new_pc_ref), .flush(flush_ref), .stall(stall_ref));
    TopModule d(.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i),
        .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id),
        .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem),
        .new_pc(new_pc_dut), .flush(flush_dut), .stall(stall_dut));

    task automatic check;
        begin
            samples = samples + 1;
            if (flush_ref !== flush_dut) errors = errors + 1;
            if (stall_ref !== stall_dut) errors = errors + 1;
            if (rst || (excepttype_i != 0) || (!stallreq_from_if && !stallreq_from_id && !stallreq_from_ex && !stallreq_from_mem)) begin
                if (new_pc_ref !== new_pc_dut) errors = errors + 1;
            end
        end
    endtask

    always @(posedge clk) begin
        #1;
        check;
    end

    initial begin
        excs[0] = 0; excs[1] = 1; excs[2] = 8; excs[3] = 10; excs[4] = 12; excs[5] = 13; excs[6] = 14;
        rst = 1; excepttype_i = 0; cp0_epc_i = 0;
        stallreq_from_if = 0; stallreq_from_id = 0; stallreq_from_ex = 0; stallreq_from_mem = 0;
        for (i = 0; i < 7; i = i + 1) begin
            @(negedge clk);
            rst = 0; cp0_epc_i = $urandom;
            excepttype_i = excs[i];
        end
        for (i = 0; i < 300; i = i + 1) begin
            @(negedge clk);
            rst = (i % 73) == 0;
            cp0_epc_i = $urandom;
            excepttype_i = (($urandom % 4) == 0) ? excs[$urandom % 7] : 32'd0;
            stallreq_from_if = $urandom;
            stallreq_from_id = $urandom;
            stallreq_from_ex = $urandom;
            stallreq_from_mem = $urandom;
        end
        @(negedge clk);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
