`timescale 1ns/1ps
module tb;
logic rst = 0;
logic [31:0] excepttype_i = 0;
logic [31:0] cp0_epc_i = 0;
logic stallreq_from_if = 0;
logic stallreq_from_id = 0;
logic stallreq_from_ex = 0;
logic stallreq_from_mem = 0;
wire [31:0] new_pc_ref;
wire [31:0] new_pc_dut;
wire flush_ref;
wire flush_dut;
wire [5:0] stall_ref;
wire [5:0] stall_dut;
integer errors=0, samples=0;
integer i,j,k;
reg [31:0] rng=32'h6d2b79f5;
function automatic [31:0] random_word;
    begin
        rng=rng^(rng<<13); rng=rng^(rng>>17); rng=rng^(rng<<5);
        random_word=rng;
    end
endfunction
// Reference X bits are unconstrained; known bits (including Z) must match.
function automatic same(input integer width, input [255:0] expected, actual);
    integer b;
    begin
        same=1;
        for(b=0;b<width;b=b+1)
            if(expected[b] !== 1'bx && expected[b] !== actual[b]) same=0;
    end
endfunction
RefModule reference(.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i), .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id), .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem), .new_pc(new_pc_ref), .flush(flush_ref), .stall(stall_ref));
TopModule dut(.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i), .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id), .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem), .new_pc(new_pc_dut), .flush(flush_dut), .stall(stall_dut));



task check;
    begin
        samples=samples+1;
        if ((!same(32, new_pc_ref, new_pc_dut)) || (!same(1, flush_ref, flush_dut)) || (!same(6, stall_ref, stall_dut))) begin
            errors=errors+1;
            if(errors<=5) $display("Mismatch at %0t",$time);
        end
    end
endtask

task step; begin #2; check; end endtask

initial begin
    
    
    
for(i=0;i<2;i=i+1) for(j=0;j<7;j=j+1) for(k=0;k<16;k=k+1) begin
 rst=i; case(j) 0:excepttype_i=0; 1:excepttype_i=1; 2:excepttype_i=8;
 3:excepttype_i=10; 4:excepttype_i=12; 5:excepttype_i=13; 6:excepttype_i=14; endcase
 cp0_epc_i=random_word(); {stallreq_from_mem,stallreq_from_ex,stallreq_from_id,stallreq_from_if}=k; step;
end

    $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule

