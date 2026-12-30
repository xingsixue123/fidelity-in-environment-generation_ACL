module RefModule(output wire readM,output logic [15:0] address,inout wire [15:0] data,input logic inputReady,reset_n,clk,output logic [15:0] num_inst,output wire [15:0] output_port);
    localparam FETCH=0,EXEC=1;
    logic state,halted;logic [15:0] pc,instruction;logic [15:0] registers[0:3];integer index;
    wire [3:0] opcode=instruction[15:12];wire [1:0] rs=instruction[11:10],rt=instruction[9:8],rd=instruction[7:6];wire [5:0] func=instruction[5:0];
    wire [15:0] source1=registers[rs],source2=registers[rt];wire [15:0] immediate={{8{instruction[7]}},instruction[7:0]};
    logic [15:0] alu_result;logic branch_condition;logic [15:0] next_pc;
    always_comb begin
        case(opcode)
            4'd0:begin alu_result=source1-source2;branch_condition=(source1!=source2);end
            4'd1:begin alu_result=source1-source2;branch_condition=(source1==source2);end
            4'd2:begin alu_result=source1;branch_condition=($signed(source1)>0);end
            4'd3:begin alu_result=source1;branch_condition=($signed(source1)<0);end
            default:begin
                branch_condition=0;
                if(opcode==4'd15)case(func)
                    0:alu_result=source1+source2;1:alu_result=source1-source2;2:alu_result=source1&source2;3:alu_result=source1|source2;
                    4:alu_result=~source1;5:alu_result=~source1+1'b1;6:alu_result=source1<<1;7:alu_result=$signed(source1)>>>1;
                    default:alu_result=0;
                endcase
                else case(opcode)
                    4,7,8:alu_result=source1+immediate;
                    5:alu_result=source1|immediate;
                    6:alu_result={instruction[7:0],8'b0};
                    default:alu_result=0;
                endcase
            end
        endcase
        if(opcode==4'd15&&(func==25||func==26))next_pc=source1;
        else if(opcode==9||opcode==10)next_pc={pc[15:12],instruction[11:0]};
        else if(opcode<=3&&branch_condition)next_pc=pc+immediate;
        else if(opcode==15&&func==29)next_pc=pc;
        else next_pc=pc+1'b1;
    end
    assign readM=reset_n&&!halted&&((state==FETCH)||(state==EXEC&&opcode==7));
    always_comb begin address=pc;if(state==EXEC&&(opcode==7||opcode==8))address=alu_result;end
    assign data=(reset_n&&state==EXEC&&opcode==8)?source2:16'bz;
    assign output_port=(reset_n&&state==EXEC&&opcode==15&&func==28)?source1:16'bz;
    always_ff @(posedge clk or negedge reset_n)begin
        if(!reset_n)begin state<=FETCH;halted<=0;pc<=0;instruction<=0;num_inst<=0;for(index=0;index<4;index=index+1)registers[index]<=0;end
        else if(!halted)begin
            if(state==FETCH)begin if(inputReady)begin instruction<=data;state<=EXEC;end end
            else if(opcode==7||opcode==8)begin
                if(inputReady)begin if(opcode==7)registers[rt]<=data;pc<=pc+1'b1;num_inst<=num_inst+1'b1;state<=FETCH;end
            end else if(opcode==15&&func==27)begin
                if(inputReady)begin registers[rd]<=data;pc<=pc+1'b1;num_inst<=num_inst+1'b1;state<=FETCH;end
            end else begin
                case(opcode)
                    4,5,6:registers[rt]<=alu_result;
                    10:registers[3]<=pc+1'b1;
                    15:begin
                        if(func<8)registers[rd]<=alu_result;
                        else if(func==26)registers[rd]<=pc+1'b1;
                        else if(func==29)halted<=1;
                    end
                    default:;
                endcase
                pc<=next_pc;num_inst<=num_inst+1'b1;state<=FETCH;
            end
        end
    end
endmodule
