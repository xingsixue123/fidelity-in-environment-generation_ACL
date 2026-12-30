`timescale 1ns/1ps
module tb;
    reg rst;
    reg [31:0] excepttype_i,cp0_epc_i;
    reg stallreq_from_if,stallreq_from_id,stallreq_from_ex,stallreq_from_mem;
    wire [31:0] rpc,dpc;
    wire rf,df;
    wire [5:0] rs,ds;
    integer errors=0,samples=0,i;
    RefModule r(.rst(rst),.excepttype_i(excepttype_i),.cp0_epc_i(cp0_epc_i),.stallreq_from_if(stallreq_from_if),.stallreq_from_id(stallreq_from_id),.stallreq_from_ex(stallreq_from_ex),.stallreq_from_mem(stallreq_from_mem),.new_pc(rpc),.flush(rf),.stall(rs));
    TopModule d(.rst(rst),.excepttype_i(excepttype_i),.cp0_epc_i(cp0_epc_i),.stallreq_from_if(stallreq_from_if),.stallreq_from_id(stallreq_from_id),.stallreq_from_ex(stallreq_from_ex),.stallreq_from_mem(stallreq_from_mem),.new_pc(dpc),.flush(df),.stall(ds));
    task check;
        begin
            #1; samples=samples+1;
            if(rpc!==(rpc^dpc^rpc) || rf!==(rf^df^rf) || rs!==(rs^ds^rs)) errors=errors+1;
        end
    endtask
    initial begin
        rst=1; excepttype_i=0; cp0_epc_i=0;
        {stallreq_from_if,stallreq_from_id,stallreq_from_ex,stallreq_from_mem}=0; check;
        rst=0; cp0_epc_i=32'hdeadbeef;
        for(i=0;i<6;i=i+1) begin
            case(i) 0:excepttype_i=1;1:excepttype_i=8;2:excepttype_i='ha;3:excepttype_i='hc;4:excepttype_i='hd;default:excepttype_i='he;endcase
            check;
        end
        excepttype_i=0;
        for(i=0;i<16;i=i+1) begin
            {stallreq_from_if,stallreq_from_id,stallreq_from_ex,stallreq_from_mem}=i; check;
        end
        for(i=0;i<500;i=i+1) begin
            rst=$urandom_range(0,7)==0; excepttype_i=0;
            case($urandom_range(0,8)) 0:excepttype_i=1;1:excepttype_i=8;2:excepttype_i='ha;3:excepttype_i='hc;4:excepttype_i='hd;5:excepttype_i='he;default:excepttype_i=0;endcase
            cp0_epc_i=$urandom;
            {stallreq_from_if,stallreq_from_id,stallreq_from_ex,stallreq_from_mem}=$urandom; check;
        end
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
