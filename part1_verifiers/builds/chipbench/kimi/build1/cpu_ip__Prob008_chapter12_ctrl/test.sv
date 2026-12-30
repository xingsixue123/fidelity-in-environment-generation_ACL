module tb;
    logic rst;logic [31:0] excepttype_i,cp0_epc_i;logic stallreq_from_if,stallreq_from_id,stallreq_from_ex,stallreq_from_mem;
    wire [31:0] rn,dn;wire rf,df;wire [5:0] rs,ds;integer errors=0,samples=0,i;
    RefModule r(.*,.new_pc(rn),.flush(rf),.stall(rs));TopModule d(.*,.new_pc(dn),.flush(df),.stall(ds));
    initial begin
        rst=1;excepttype_i=0;cp0_epc_i=0;stallreq_from_if=0;stallreq_from_id=0;stallreq_from_ex=0;stallreq_from_mem=0;#1;
        for(i=0;i<4000;i=i+1)begin
            rst=($urandom%20)==0;cp0_epc_i=$urandom;{stallreq_from_mem,stallreq_from_ex,stallreq_from_id,stallreq_from_if}=$urandom;
            case(i%12)0:excepttype_i=0;1:excepttype_i=1;2:excepttype_i=8;3:excepttype_i=10;4:excepttype_i=12;5:excepttype_i=13;6:excepttype_i=14;default:excepttype_i=$urandom;endcase
            #1;samples=samples+1;if({rn,rf,rs}!=={dn,df,ds})errors=errors+1;
        end
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
