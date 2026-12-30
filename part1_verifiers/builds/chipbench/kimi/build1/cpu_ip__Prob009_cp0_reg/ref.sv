module RefModule(input logic clk,rst,we_i,input logic [4:0] waddr_i,raddr_i,input logic [31:0] data_i,excepttype_i,
    input logic [5:0] int_i,input logic [31:0] current_inst_addr_i,input logic is_in_delayslot_i,
    output logic [31:0] data_o,count_o,compare_o,status_o,cause_o,epc_o,config_o,prid_o,output logic timer_int_o);
    wire exception=(excepttype_i==1||excepttype_i==8||excepttype_i==10||excepttype_i==12||excepttype_i==13);
    always_ff @(posedge clk)begin
        if(rst)begin count_o<=0;compare_o<=0;status_o<=32'h10000000;cause_o<=0;epc_o<=0;config_o<=32'h8000;prid_o<=32'h004c0102;timer_int_o<=0;end
        else begin
            count_o<=count_o+1'b1;cause_o[15:10]<=int_i;
            if(compare_o!=0&&count_o==compare_o)timer_int_o<=1;
            if(we_i)case(waddr_i)
                9:count_o<=data_i;11:begin compare_o<=data_i;timer_int_o<=0;end
                12:status_o<=data_i;13:begin cause_o[9:8]<=data_i[9:8];cause_o[23:22]<=data_i[23:22];end
                14:epc_o<=data_i;default:begin end
            endcase
            if(exception)begin
                status_o[1]<=1;
                case(excepttype_i)1:cause_o[6:2]<=0;8:cause_o[6:2]<=8;10:cause_o[6:2]<=10;12:cause_o[6:2]<=12;default:cause_o[6:2]<=13;endcase
                if(excepttype_i==1||!status_o[1])begin
                    cause_o[31]<=is_in_delayslot_i;epc_o<=is_in_delayslot_i?current_inst_addr_i-4:current_inst_addr_i;
                end
            end else if(excepttype_i==14)status_o[1]<=0;
        end
    end
    always_comb begin
        data_o=0;
        if(!rst)case(raddr_i)9:data_o=count_o;11:data_o=compare_o;12:data_o=status_o;13:data_o=cause_o;14:data_o=epc_o;15:data_o=prid_o;16:data_o=config_o;default:data_o=0;endcase
    end
endmodule
