module RefModule(output logic readM,output logic [15:0] address,inout wire [15:0] data,
    input logic inputReady,reset_n,clk,output logic [15:0] num_inst,output wire [15:0] output_port);
    localparam FETCH=0,EXECUTE=1,MEMORY=2,HALTED=3;
    logic [1:0] state;logic [15:0] pc,instruction,effective_address;logic [15:0] registers[0:3];integer index;
    wire [3:0] opcode=instruction[15:12];wire [5:0] func=instruction[5:0];
    wire [1:0] rs=instruction[11:10],rt=instruction[9:8],rd=instruction[7:6];
    wire [15:0] immediate={{8{instruction[7]}},instruction[7:0]};
    wire [15:0] source1=registers[rs],source2=registers[rt];
    wire [15:0] sum=source1+immediate;
    wire branch_taken=(opcode==0&&source1!=source2)||(opcode==1&&source1==source2)||
        (opcode==2&&$signed(source1)>0)||(opcode==3&&$signed(source1)<0);
    always_comb begin
        readM=reset_n&&((state==FETCH)||(state==MEMORY&&opcode==7));
        address=(state==MEMORY)?effective_address:pc;
    end
    assign data=(reset_n&&state==MEMORY&&opcode==8)?source2:16'bz;
    assign output_port=(reset_n&&state==EXECUTE&&opcode==15&&func==28)?source1:16'bz;
    always_ff @(posedge clk or negedge reset_n)begin
        if(!reset_n)begin state<=FETCH;pc<=0;instruction<=0;effective_address<=0;num_inst<=0;for(index=0;index<4;index=index+1)registers[index]<=0;end
        else case(state)
            FETCH:if(inputReady)begin instruction<=data;state<=EXECUTE;end
            EXECUTE:begin
                if(opcode==7||opcode==8)begin effective_address<=sum;state<=MEMORY;end
                else if(opcode==15&&func==27)begin if(inputReady)begin registers[rd]<=data;pc<=pc+1'b1;num_inst<=num_inst+1'b1;state<=FETCH;end end
                else begin
                    num_inst<=num_inst+1'b1;pc<=pc+1'b1;state<=FETCH;
                    if(opcode==15)case(func)
                        0:registers[rd]<=source1+source2;1:registers[rd]<=source1-source2;
                        2:registers[rd]<=source1&source2;3:registers[rd]<=source1|source2;
                        4:registers[rd]<=~source1;5:registers[rd]<=(~source1)+1'b1;
                        6:registers[rd]<=source1<<1;7:registers[rd]<=$signed(source1)>>>1;
                        25:pc<=source1;26:begin registers[rd]<=pc+1'b1;pc<=source1;end
                        29:begin state<=HALTED;pc<=pc;end default:begin end
                    endcase
                    else case(opcode)
                        0,1,2,3:if(branch_taken)pc<=pc+immediate;
                        4:registers[rt]<=source1+immediate;5:registers[rt]<=source1|immediate;
                        6:registers[rt]<={instruction[7:0],8'b0};
                        9:pc<={pc[15:12],instruction[11:0]};
                        10:begin registers[3]<=pc+1'b1;pc<={pc[15:12],instruction[11:0]};end
                        default:begin end
                    endcase
                end
            end
            MEMORY:if(inputReady)begin
                if(opcode==7)registers[rt]<=data;
                pc<=pc+1'b1;num_inst<=num_inst+1'b1;state<=FETCH;
            end
            default:begin state<=HALTED;end
        endcase
    end
endmodule
