module RefModule(
    input clk, rst_n, read_en, write_en,
    input [7:0] read_addr, write_addr,
    input [3:0] write_data,
    output logic [3:0] read_data
);
    logic [3:0] mem [0:7];
    always_ff @(posedge clk or negedge rst_n) begin
        if(!rst_n) begin
            integer init_i;
            for(init_i=0; init_i<8; init_i=init_i+1) mem[init_i] <= 0;
            read_data<=0;
        end
        else begin
            if(write_en) mem[write_addr[2:0]] <= write_data;
            if(read_en) read_data <= mem[read_addr[2:0]];
        end
    end
endmodule
