module RefModule(input logic clk,rst_n,read_en,write_en,input logic [7:0] read_addr,write_addr,input logic [3:0] write_data,output logic [3:0] read_data);
    logic [3:0] memory[0:7];integer i;
    always_ff @(posedge clk or negedge rst_n)begin
        if(!rst_n)begin read_data<=0;for(i=0;i<8;i=i+1)memory[i]<=0;end else begin if(write_en)memory[write_addr[2:0]]<=write_data;if(read_en)read_data<=memory[read_addr[2:0]];end
    end
endmodule
