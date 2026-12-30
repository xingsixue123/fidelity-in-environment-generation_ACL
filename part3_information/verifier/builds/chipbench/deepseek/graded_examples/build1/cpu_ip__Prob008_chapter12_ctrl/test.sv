`timescale 1ns/1ps
module tb;
    reg rst;
    reg [31:0] excepttype_i, cp0_epc_i;
    reg stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem;
    wire [31:0] new_pc_r, new_pc_d;
    wire flush_r, flush_d;
    wire [5:0] stall_r, stall_d;
    integer errors = 0, samples = 0, i, s;
    reg [31:0] excs [0:9];

    RefModule refmod(.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i),
        .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id),
        .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem),
        .new_pc(new_pc_r), .flush(flush_r), .stall(stall_r));
    TopModule dut(.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i),
        .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id),
        .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem),
        .new_pc(new_pc_d), .flush(flush_d), .stall(stall_d));

    task check;
        begin
            samples = samples + 1;
            if ({new_pc_d,flush_d,stall_d} !== {new_pc_r,flush_r,stall_r}) begin
                if (errors < 5) $display("MISMATCH at %0t: rst=%b exc=%h epc=%h stalls=%b%b%b%b ref=%h/%b/%b dut=%h/%b/%b",
                    $time, rst, excepttype_i, cp0_epc_i, stallreq_from_mem,stallreq_from_ex,stallreq_from_id,stallreq_from_if,
                    new_pc_r,flush_r,stall_r,new_pc_d,flush_d,stall_d);
                errors = errors + 1;
            end
        end
    endtask

    initial begin
        excs[0]=0; excs[1]=1; excs[2]=8; excs[3]=10; excs[4]=12; excs[5]=13; excs[6]=14;
        excs[7]=32'hdeadbeef; excs[8]=2; excs[9]=16'hffffffff;
        rst=1; excepttype_i=0; cp0_epc_i=32'h12345678; {stallreq_from_if,stallreq_from_id,stallreq_from_ex,stallreq_from_mem}=0;
        #1; check;
        rst=0;
        for (i=0; i<7; i=i+1) begin
            excepttype_i=excs[i]; cp0_epc_i=$urandom; {stallreq_from_if,stallreq_from_id,stallreq_from_ex,stallreq_from_mem}=$urandom; #1; check;
            excepttype_i=0;
            for (s=0; s<16; s=s+1) begin
                {stallreq_from_mem,stallreq_from_ex,stallreq_from_id,stallreq_from_if}=s; #1; check;
            end
            excepttype_i=excs[i]; #1; check;
        end
        for (i=0; i<500; i=i+1) begin
            excepttype_i=$urandom; cp0_epc_i=$urandom; rst=$urandom; {stallreq_from_if,stallreq_from_id,stallreq_from_ex,stallreq_from_mem}=$urandom; #1; check;
        end
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
