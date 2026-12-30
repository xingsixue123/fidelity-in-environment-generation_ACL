module RefModule(input clk,rst_n,read_en,write_en,input [7:0] read_addr,write_addr,input [3:0] write_data,output reg [3:0] read_data);
    reg [3:0] memory[0:7];
    integer index;
    initial begin read_data=0;for(index=0;index<8;index=index+1)memory[index]=0;end
    always @(negedge rst_n)read_data<=0;
    always @(posedge clk)begin
        if(!rst_n)read_data<=0;
        else begin
            if(read_en)read_data<=memory[read_addr[2:0]];
            if(write_en)memory[write_addr[2:0]]<=write_data;
        end
    end
endmodule
