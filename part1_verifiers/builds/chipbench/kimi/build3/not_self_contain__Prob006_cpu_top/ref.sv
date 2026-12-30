module RefModule(output logic readM,output logic[15:0] address,inout wire[15:0] data,
    input inputReady,reset_n,clk,output logic[15:0] num_inst,output logic[15:0] output_port);
    typedef enum logic[1:0]{FETCH,EXECUTE,MEMORY,HALTED}state_t;state_t state;
    logic[15:0]pc,instruction,registers[0:3];integer index;
    wire[3:0]opcode=instruction[15:12];wire[5:0]func=instruction[5:0];
    wire[1:0]rs=instruction[11:10],rt=instruction[9:8],rd=instruction[7:6];
    wire[15:0]immediate={{8{instruction[7]}},instruction[7:0]};
    wire[15:0]memory_address=registers[rs]+immediate;
    wire r_type=(opcode==4'hf);
    always_comb begin
        readM=0;address=pc;output_port=16'bz;
        if(reset_n)case(state)
            FETCH:readM=1;
            EXECUTE:begin
                if(r_type&&func==27)readM=1;
                if(r_type&&func==28)output_port=registers[rs];
            end
            MEMORY:begin address=memory_address;readM=(opcode==7);end
            default:begin end
        endcase
    end
    assign data=(reset_n&&state==MEMORY&&opcode==8)?registers[rt]:16'bz;
    always @(posedge clk or negedge reset_n)begin
        if(!reset_n)begin
            state<=FETCH;pc<=0;instruction<=0;num_inst<=0;
            for(index=0;index<4;index=index+1)registers[index]<=0;
        end else case(state)
            FETCH:if(inputReady)begin instruction<=data;state<=EXECUTE;end
            EXECUTE:begin
                if(r_type)case(func)
                    0,1,2,3,4,5,6,7:begin
                        case(func)
                            0:registers[rd]<=registers[rs]+registers[rt];
                            1:registers[rd]<=registers[rs]-registers[rt];
                            2:registers[rd]<=registers[rs]&registers[rt];
                            3:registers[rd]<=registers[rs]|registers[rt];
                            4:registers[rd]<=~registers[rs];
                            5:registers[rd]<=-registers[rs];
                            6:registers[rd]<=registers[rs]<<1;
                            default:registers[rd]<=$signed(registers[rs])>>>1;
                        endcase
                        pc<=pc+1;num_inst<=num_inst+1;state<=FETCH;
                    end
                    25:begin pc<=registers[rs];num_inst<=num_inst+1;state<=FETCH;end
                    26:begin registers[rd]<=pc+1;pc<=registers[rs];num_inst<=num_inst+1;state<=FETCH;end
                    27:if(inputReady)begin registers[rd]<=data;pc<=pc+1;num_inst<=num_inst+1;state<=FETCH;end
                    29:begin num_inst<=num_inst+1;state<=HALTED;end
                    default:begin pc<=pc+1;num_inst<=num_inst+1;state<=FETCH;end
                endcase
                else case(opcode)
                    4:begin registers[rt]<=registers[rs]+immediate;pc<=pc+1;num_inst<=num_inst+1;state<=FETCH;end
                    5:begin registers[rt]<=registers[rs]|immediate;pc<=pc+1;num_inst<=num_inst+1;state<=FETCH;end
                    6:begin registers[rt]<={instruction[7:0],8'b0};pc<=pc+1;num_inst<=num_inst+1;state<=FETCH;end
                    7,8:state<=MEMORY;
                    0:begin pc<=(registers[rs]!=registers[rt])?pc+immediate:pc+1;num_inst<=num_inst+1;state<=FETCH;end
                    1:begin pc<=(registers[rs]==registers[rt])?pc+immediate:pc+1;num_inst<=num_inst+1;state<=FETCH;end
                    2:begin pc<=($signed(registers[rs])>0)?pc+immediate:pc+1;num_inst<=num_inst+1;state<=FETCH;end
                    3:begin pc<=($signed(registers[rs])<0)?pc+immediate:pc+1;num_inst<=num_inst+1;state<=FETCH;end
                    9:begin pc<={pc[15:12],instruction[11:0]};num_inst<=num_inst+1;state<=FETCH;end
                    10:begin registers[3]<=pc+1;pc<={pc[15:12],instruction[11:0]};num_inst<=num_inst+1;state<=FETCH;end
                    default:begin pc<=pc+1;num_inst<=num_inst+1;state<=FETCH;end
                endcase
            end
            MEMORY:if(inputReady)begin
                if(opcode==7)registers[rt]<=data;
                pc<=pc+1;num_inst<=num_inst+1;state<=FETCH;
            end
            default:begin end
        endcase
    end
endmodule
