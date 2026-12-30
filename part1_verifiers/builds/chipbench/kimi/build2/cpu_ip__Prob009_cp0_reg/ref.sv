module RefModule(input logic clk,rst,we_i,input logic [4:0] waddr_i,raddr_i,input logic [31:0] data_i,excepttype_i,input logic [5:0] int_i,input logic [31:0] current_inst_addr_i,input logic is_in_delayslot_i,output logic [31:0] data_o,count_o,compare_o,status_o,cause_o,epc_o,config_o,prid_o,output logic timer_int_o);
    always_comb begin
        data_o=0;
        if(!rst)case(raddr_i)5'd9:data_o=count_o;5'd11:data_o=compare_o;5'd12:data_o=status_o;5'd13:data_o=cause_o;5'd14:data_o=epc_o;5'd15:data_o=prid_o;5'd16:data_o=config_o;default:data_o=0;endcase
    end
    always_ff @(posedge clk)begin
        if(rst)begin count_o<=0;compare_o<=0;status_o<=32'h10000000;cause_o<=0;epc_o<=0;config_o<=32'h00008000;prid_o<=32'h004c0102;timer_int_o<=0;end
        else begin
            cause_o[15:10]<=int_i;
            if(we_i&&waddr_i==9)count_o<=data_i;else count_o<=count_o+1'b1;
            if(compare_o!=0&&count_o==compare_o)timer_int_o<=1;
            if(we_i)case(waddr_i)
                5'd11:begin compare_o<=data_i;timer_int_o<=0;end
                5'd12:status_o<=data_i;
                5'd13:cause_o[9:8]<=data_i[9:8];
                5'd14:epc_o<=data_i;
                default:;
            endcase
            case(excepttype_i)
                32'h1:begin
                    status_o[1]<=1;cause_o[6:2]<=0;
                    if(is_in_delayslot_i)begin epc_o<=current_inst_addr_i-4;cause_o[31]<=1;end else begin epc_o<=current_inst_addr_i;cause_o[31]<=0;end
                end
                32'h8,32'ha,32'hc,32'hd:begin
                    status_o[1]<=1;
                    case(excepttype_i)32'h8:cause_o[6:2]<=8;32'ha:cause_o[6:2]<=10;32'hc:cause_o[6:2]<=12;default:cause_o[6:2]<=13;endcase
                    if(!status_o[1])begin if(is_in_delayslot_i)begin epc_o<=current_inst_addr_i-4;cause_o[31]<=1;end else begin epc_o<=current_inst_addr_i;cause_o[31]<=0;end end
                end
                32'he:status_o[1]<=0;
                default:;
            endcase
        end
    end
endmodule
