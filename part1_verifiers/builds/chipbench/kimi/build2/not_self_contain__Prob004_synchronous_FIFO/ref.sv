module RefModule #(parameter WIDTH=8,DEPTH=16)(input logic clk,rst_n,winc,rinc,input logic [WIDTH-1:0] wdata,output logic wfull,rempty,output logic [WIDTH-1:0] rdata);
    localparam AW=$clog2(DEPTH);logic [WIDTH-1:0] memory[0:DEPTH-1];logic [AW-1:0] wpointer,rpointer;logic [AW:0] count;
    wire write_accept=winc&&!wfull;wire read_accept=rinc&&!rempty;
    always_comb begin wfull=(count==DEPTH);rempty=(count==0);end
    always_ff @(posedge clk or negedge rst_n)begin
        if(!rst_n)begin wpointer<=0;rpointer<=0;count<=0;rdata<=0;end
        else begin
            if(write_accept)begin memory[wpointer]<=wdata;wpointer<=wpointer+1'b1;end
            if(read_accept)begin rdata<=memory[rpointer];rpointer<=rpointer+1'b1;end
            case({write_accept,read_accept})2'b10:count<=count+1'b1;2'b01:count<=count-1'b1;default:;endcase
        end
    end
endmodule
